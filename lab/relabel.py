"""The blind re-label (GS-7, GS-8): does the owner label the same cases the same way again?

    python -m lab.relabel sample     # 20 random gold cases, descriptions only
    python -m lab.relabel score      # agreement and Cohen's kappa against 0.8
    python -m lab.relabel settled    # refuses while any disagreement is unresolved

`sample` refuses within two days of the gold build, so the owner is not simply
remembering. The sheet holds descriptions only; the first labels stay hidden
until `score` compares them.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import random
import sys
from pathlib import Path

from lab.records import TIERS
from lab.stats import SEED, cohen_kappa, kappa_bootstrap

ROOT = Path(__file__).resolve().parent.parent
GOLD_PATH = ROOT / "data" / "gold" / "gold-v1.jsonl"
META_PATH = ROOT / "data" / "gold" / "gold-v1.meta.json"
OUT_DIR = ROOT / "data" / "gold" / "relabel"
SAMPLE_SIZE = 20
MIN_GAP_DAYS = 2
TARGET = 0.8
SHEET_COLUMNS = ("id", "description", "relabel_tier", "note")
RESOLUTION_COLUMNS = (
    "id",
    "first_label",
    "second_label",
    "resolution",
    "guideline_version",
)


class RelabelError(Exception):
    """The re-label cannot go ahead or its files are malformed."""


def meets_target(kappa: float | None) -> bool:
    """ADR-004: kappa is compared with 0.8 after rounding to two decimals."""
    return kappa is not None and round(kappa, 2) >= TARGET


def _gold(path: Path) -> tuple[dict[str, dict], str]:
    """(cases by id, sha256 of the file's bytes)."""
    data = path.read_bytes()
    cases = {}
    for line in data.decode("utf-8").split("\n"):
        if line.strip():
            case = json.loads(line)
            cases[case["id"]] = case
    if not cases:
        raise RelabelError(f"{path} holds no gold cases")
    return cases, hashlib.sha256(data).hexdigest()


def _read_csv(path: Path, columns: tuple[str, ...]) -> list[dict[str, str]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if tuple(reader.fieldnames or ()) != columns:
                raise RelabelError(f"{path}: the columns must be {', '.join(columns)}")
            rows = list(reader)
    except csv.Error as exc:
        raise RelabelError(f"{path} cannot be read as CSV: {exc}") from exc
    for n, row in enumerate(rows, start=2):
        if None in row:  # more cells than columns, e.g. an unquoted comma
            raise RelabelError(
                f"{path} row {n}: more cells than columns; quote any text with commas"
            )
    # A short row leaves missing cells as None; treat them as empty. Rows that are
    # entirely empty (spreadsheets sometimes add them) are skipped.
    cleaned = [
        {k: (v or "").strip() for k, v in row.items() if k is not None} for row in rows
    ]
    return [row for row in cleaned if any(row.values())]


def sample(
    gold: Path = GOLD_PATH,
    meta: Path = META_PATH,
    out_dir: Path = OUT_DIR,
    today: datetime.date | None = None,
    seed: int = SEED,
) -> dict:
    """Write the blind sheet and the record; return the record.

    The sheet shows neutral aliases (R01 to R20) in a shuffled order: gold ids and
    their order would hint at the answers. The alias map stays in record.json.
    """
    date_given = today is not None
    today = today or datetime.date.today()
    info = json.loads(meta.read_text(encoding="utf-8"))
    built = datetime.date.fromisoformat(info["build_date"])
    gap = (today - built).days
    if gap < MIN_GAP_DAYS:
        raise RelabelError(
            f"the gold set was built on {built}; the re-label must wait at least "
            f"{MIN_GAP_DAYS} days (it has been {gap})"
        )
    for name in ("sheet.csv", "record.json", "score.json", "resolutions.csv"):
        if (out_dir / name).exists():
            raise RelabelError(
                f"{out_dir / name} already exists; it may hold the owner's work"
            )
    cases, digest = _gold(gold)
    if digest != info["sha256"]:
        raise RelabelError(f"{gold} does not match the fingerprint in {meta}")
    if len(cases) < SAMPLE_SIZE:
        raise RelabelError(f"the gold set has only {len(cases)} cases")
    rng = random.Random(seed)
    ids = rng.sample(sorted(cases), SAMPLE_SIZE)  # random order, not id order
    aliases = {f"R{n:02d}": gold_id for n, gold_id in enumerate(ids, start=1)}
    record = {
        "seed": seed,
        "date": today.isoformat(),
        "date_given_on_command_line": date_given,
        "gap_days": gap,
        "aliases": aliases,
        "gold_version": info["gold_version"],
        "gold_sha256": info["sha256"],
        "guideline_version": info["guideline_version"],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "sheet.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
        writer.writeheader()
        for alias, gold_id in aliases.items():
            writer.writerow(
                {
                    "id": alias,
                    "description": cases[gold_id]["description"],
                    "relabel_tier": "",
                    "note": "",
                }
            )
    (out_dir / "record.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    return record


def _read_sheet(path: Path, record: dict, cases: dict[str, dict]) -> dict[str, str]:
    """alias -> the owner's tier; every sampled alias exactly once, next to its own description."""
    labels, problems = {}, []
    for row in _read_csv(path, SHEET_COLUMNS):
        alias, tier = row["id"], row["relabel_tier"].lower()
        gold_id = record["aliases"].get(alias)
        if (
            gold_id is not None
            and row["description"] != cases[gold_id]["description"].strip()
        ):
            problems.append(
                f"{alias}: the description is not the one sampled for it (was the sheet re-sorted?)"
            )
        if alias in labels:
            problems.append(f"{alias}: appears more than once")
        if tier not in TIERS:
            problems.append(
                f"{alias}: relabel_tier {row['relabel_tier']!r} must be one of {', '.join(TIERS)}"
            )
        labels[alias] = tier
    if sorted(labels) != sorted(record["aliases"]):
        problems.append("the sheet's ids differ from the sampled ids in record.json")
    if problems:
        raise RelabelError("\n".join(problems))
    return labels


def score(gold: Path = GOLD_PATH, out_dir: Path = OUT_DIR, seed: int = SEED) -> dict:
    """Compare the owner's second labels with the gold; write score.json and resolutions.csv."""
    record = json.loads((out_dir / "record.json").read_text(encoding="utf-8"))
    for name in ("score.json", "resolutions.csv"):
        if (out_dir / name).exists():
            raise RelabelError(
                f"{out_dir / name} already exists: the gold labels have been seen, so the sheet "
                "cannot be re-scored; record any slip in the resolution column instead"
            )
    cases, digest = _gold(gold)
    if digest != record["gold_sha256"]:
        raise RelabelError(
            f"{gold} is not the gold set that was sampled (fingerprint differs)"
        )
    second = _read_sheet(out_dir / "sheet.csv", record, cases)
    aliases = record["aliases"]
    first = [cases[aliases[a]]["gold"]["tier"] for a in aliases]
    again = [second[a] for a in aliases]
    kappa = cohen_kappa(first, again)
    interval = kappa_bootstrap(first, again, seed)
    disagreements = [
        {
            "id": aliases[a],
            "first_label": f,
            "second_label": s,
            "resolution": "",
            "guideline_version": record["guideline_version"],
        }
        for a, f, s in zip(aliases, first, again, strict=True)
        if f != s
    ]
    result = {
        "n": len(aliases),
        "agreed": sum(a == b for a, b in zip(first, again, strict=True)),
        "kappa": None if kappa is None else round(kappa, 4),
        "low": None if interval is None else round(interval[0], 4),
        "high": None if interval is None else round(interval[1], 4),
        "skipped_resamples": None if interval is None else interval[2],
        "target": TARGET,
        "meets_target": meets_target(kappa),
        "gold_version": record["gold_version"],
        "gold_sha256": record["gold_sha256"],
        "gap_days": record["gap_days"],
        "disagreements": [
            {k: d[k] for k in ("id", "first_label", "second_label")}
            for d in disagreements
        ],
    }
    (out_dir / "score.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    with (out_dir / "resolutions.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RESOLUTION_COLUMNS)
        writer.writeheader()
        writer.writerows(disagreements)
    return result


def unresolved(out_dir: Path = OUT_DIR) -> list[str]:
    """Problems that keep the re-label from being settled (GS-8); empty when settled.

    The resolutions file must hold exactly the disagreements recorded at score time,
    each with a resolution.
    """
    expected = json.loads((out_dir / "score.json").read_text(encoding="utf-8"))[
        "disagreements"
    ]
    listed = _read_csv(out_dir / "resolutions.csv", RESOLUTION_COLUMNS)
    ids = [r["id"] for r in listed]
    problems = [
        f"{i}: appears more than once" for i in sorted(set(ids)) if ids.count(i) > 1
    ]
    rows = {r["id"]: r for r in listed}
    for d in expected:
        row = rows.get(d["id"])
        if row is None:
            problems.append(f"{d['id']}: missing from resolutions.csv")
        elif (row["first_label"], row["second_label"]) != (
            d["first_label"],
            d["second_label"],
        ):
            problems.append(f"{d['id']}: labels differ from those recorded at scoring")
        elif not row["resolution"]:
            problems.append(f"{d['id']}: unresolved")
    problems += [
        f"{i}: not a disagreement recorded at scoring"
        for i in rows
        if i not in {d["id"] for d in expected}
    ]
    return problems


def _fmt(x: float | None) -> str:
    return "not defined" if x is None else f"{x:.2f}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m lab.relabel", description="The blind re-label of 20 gold cases."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("sample", help="pick 20 cases and write the blind sheet")
    s.add_argument("--gold", type=Path, default=GOLD_PATH)
    s.add_argument("--meta", type=Path, default=META_PATH)
    s.add_argument("--out", type=Path, default=OUT_DIR)
    s.add_argument("--today", type=datetime.date.fromisoformat, default=None)
    c = sub.add_parser("score", help="compare the owner's labels with the gold")
    c.add_argument("--gold", type=Path, default=GOLD_PATH)
    c.add_argument("--out", type=Path, default=OUT_DIR)
    d = sub.add_parser("settled", help="refuse while any disagreement is unresolved")
    d.add_argument("--out", type=Path, default=OUT_DIR)
    args = parser.parse_args(argv)
    try:
        if args.command == "sample":
            record = sample(args.gold, args.meta, args.out, args.today)
            print(
                f"wrote {args.out / 'sheet.csv'}: {len(record['aliases'])} cases, {record['gap_days']} days after the build"
            )
            return 0
        if args.command == "score":
            r = score(args.gold, args.out)
            verdict = "meets the target" if r["meets_target"] else "is below the target"
            print(
                f"Agreed on {r['agreed']} of {r['n']} tiers. Cohen's kappa {_fmt(r['kappa'])} "
                f"(95% interval {_fmt(r['low'])} to {_fmt(r['high'])}), which {verdict} of {TARGET}. "
                f"{r['n'] - r['agreed']} disagreement(s) written to resolutions.csv."
            )
            return 0
        problems = unresolved(args.out)
        if problems:
            print("not settled:\n" + "\n".join(problems), file=sys.stderr)
            return 1
        print("every disagreement has a resolution")
        return 0
    except (RelabelError, OSError, ValueError, KeyError) as exc:
        print(f"relabel {args.command} refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
