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


def _gold(path: Path) -> dict[str, dict]:
    cases = {}
    for line in path.read_text(encoding="utf-8").split("\n"):
        if line.strip():
            case = json.loads(line)
            cases[case["id"]] = case
    if not cases:
        raise RelabelError(f"{path} holds no gold cases")
    return cases


def sample(
    gold: Path = GOLD_PATH,
    meta: Path = META_PATH,
    out_dir: Path = OUT_DIR,
    today: datetime.date | None = None,
    seed: int = SEED,
) -> dict:
    """Write the blind sheet and the record; return the record."""
    today = today or datetime.date.today()
    info = json.loads(meta.read_text(encoding="utf-8"))
    built = datetime.date.fromisoformat(info["build_date"])
    gap = (today - built).days
    if gap < MIN_GAP_DAYS:
        raise RelabelError(
            f"the gold set was built on {built}; the re-label must wait at least "
            f"{MIN_GAP_DAYS} days (it has been {gap})"
        )
    if (out_dir / "sheet.csv").exists():
        raise RelabelError(
            f"{out_dir / 'sheet.csv'} already exists; it may hold the owner's labels"
        )
    cases = _gold(gold)
    if len(cases) < SAMPLE_SIZE:
        raise RelabelError(f"the gold set has only {len(cases)} cases")
    ids = sorted(random.Random(seed).sample(sorted(cases), SAMPLE_SIZE))
    record = {
        "seed": seed,
        "date": today.isoformat(),
        "gap_days": gap,
        "ids": ids,
        "gold_version": info["gold_version"],
        "gold_sha256": info["sha256"],
        "guideline_version": info["guideline_version"],
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "sheet.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
        writer.writeheader()
        for i in ids:
            writer.writerow(
                {
                    "id": i,
                    "description": cases[i]["description"],
                    "relabel_tier": "",
                    "note": "",
                }
            )
    (out_dir / "record.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    return record


def _read_sheet(path: Path, record: dict) -> dict[str, str]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != SHEET_COLUMNS:
            raise RelabelError(
                f"{path}: the columns must be {', '.join(SHEET_COLUMNS)}"
            )
        rows = list(reader)
    labels, problems = {}, []
    for row in rows:
        tier = row["relabel_tier"].strip().lower()
        if tier not in TIERS:
            problems.append(
                f"{row['id']}: relabel_tier {row['relabel_tier']!r} must be one of {', '.join(TIERS)}"
            )
        labels[row["id"].strip()] = tier
    if sorted(labels) != sorted(record["ids"]):
        problems.append("the sheet's ids differ from the sampled ids in record.json")
    if problems:
        raise RelabelError("\n".join(problems))
    return labels


def score(gold: Path = GOLD_PATH, out_dir: Path = OUT_DIR, seed: int = SEED) -> dict:
    """Compare the owner's second labels with the gold; write score.json and resolutions.csv."""
    record = json.loads((out_dir / "record.json").read_text(encoding="utf-8"))
    cases = _gold(gold)
    second = _read_sheet(out_dir / "sheet.csv", record)
    ids = record["ids"]
    first = [cases[i]["gold"]["tier"] for i in ids]
    again = [second[i] for i in ids]
    kappa = cohen_kappa(first, again)
    interval = kappa_bootstrap(first, again, seed)
    result = {
        "n": len(ids),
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
    }
    disagreements = [
        {
            "id": i,
            "first_label": f,
            "second_label": s,
            "resolution": "",
            "guideline_version": record["guideline_version"],
        }
        for i, f, s in zip(ids, first, again, strict=True)
        if f != s
    ]
    path = out_dir / "resolutions.csv"
    if path.exists():
        raise RelabelError(
            f"{path} already exists; it may hold the owner's resolutions"
        )
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RESOLUTION_COLUMNS)
        writer.writeheader()
        writer.writerows(disagreements)
    (out_dir / "score.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return result


def unresolved(out_dir: Path = OUT_DIR) -> list[str]:
    """Ids of disagreements still lacking a resolution (GS-8)."""
    with (out_dir / "resolutions.csv").open(encoding="utf-8-sig", newline="") as f:
        return [r["id"] for r in csv.DictReader(f) if not r["resolution"].strip()]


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
                f"wrote {args.out / 'sheet.csv'}: {len(record['ids'])} cases, {record['gap_days']} days after the build"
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
        open_ids = unresolved(args.out)
        if open_ids:
            print(
                f"{len(open_ids)} unresolved disagreement(s): {', '.join(open_ids)}",
                file=sys.stderr,
            )
            return 1
        print("every disagreement has a resolution")
        return 0
    except (RelabelError, OSError, ValueError, KeyError) as exc:
        print(f"relabel {args.command} refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
