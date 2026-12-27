"""The bake-off comparison table (specs/data-and-evaluation.md; BO-1, BO-3, BO-5, BO-8).

Command:
    python -m lab.compare        writes results/bakeoff/comparison.md

Reads every registered candidate's run.json and outputs.jsonl (or excluded.md), the model
registry and the licence verdict table. Every score is recomputed from the saved answers
and the pinned gold set, and must equal the stored metrics.json. The table states measures
only; Claude's recommendation is a separate file, results/bakeoff/recommendation.md, which
this command never writes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tomllib
from pathlib import Path

from lab.bakeoff import (
    BAKEOFF_GOLD,
    BAKEOFF_PROMPT_SHA256,
    MAX_TOKENS,
    REGISTRY_PATH,
    RESULTS_DIR,
    BakeoffError,
    RegistryError,
    _printable,
    _scrub,
    compare_runs,
    load_registry,
)
from lab.evaluate import (
    EvaluationError,
    Measures,
    evaluate,
    load_gold,
    load_outputs,
    metrics_json,
)
from lab.stats import wilson

ROOT = Path(__file__).resolve().parent.parent
LICENCE_PATH = ROOT / "docs" / "bakeoff" / "licence-criteria.md"
START, END = "<!-- licence-verdicts:start -->", "<!-- licence-verdicts:end -->"
CRITERIA = {
    "L1": "commercial use",
    "L2": "fine-tuning and sharing",
    "L3": "intended use",
    "L4": "stable terms",
    "L5": "provenance",
    "L6": "open, standard licence",
    "L7": "legal exposure",
}
MUST = ("L1", "L2", "L3")
LICENCE_COLUMNS = ["slug", "licence", "country", *CRITERIA, "verdict"]
CELL_VALUES = {"pass", "conditional", "fail"}
# Candidates considered and not run, kept on record (BO-8; decision D-BO-3). Dropped
# from the table if a candidate with that slug prefix is later registered.
DECLINED = {
    "olmo": "OLMo 2 1B Instruct: declined 2026-12-26 (decision D-BO-3): only partial or "
    "base-model 4-bit MLX builds were available",
}


class CompareError(Exception):
    """The comparison cannot be built as the files stand; the message says why."""


def _cell(text) -> str:
    """Registry or file text made safe for one Markdown table cell."""
    return " ".join(str(text).replace("|", "/").split())


def expected_verdict(row: dict) -> str:
    """The verdict the criteria's own rule gives (licence-criteria.md, Verdicts)."""
    if any(row[c] == "fail" for c in MUST):
        return "not acceptable"
    if all(row[c] == "pass" for c in CRITERIA):
        return "acceptable"
    return "acceptable with conditions"


def load_licence_verdicts(path: Path, slugs: set[str]) -> dict[str, dict]:
    """The marked verdict table: exactly one consistent row per registered candidate."""
    name = Path(path).name
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CompareError(f"{name}: cannot read ({exc})") from exc
    if (
        text.count(START) != 1
        or text.count(END) != 1
        or text.index(START) > text.index(END)
    ):
        raise CompareError(f"{name}: the verdict table markers are missing")
    block = text[text.index(START) + len(START) : text.index(END)]
    rows = [line.strip() for line in block.splitlines() if line.strip()]
    if any(not (line.startswith("|") and line.endswith("|")) for line in rows):
        raise CompareError(f"{name}: a line in the verdict table is not a table row")
    if len(rows) < 2:
        raise CompareError(f"{name}: the verdict table is empty")
    header = [c.strip() for c in rows[0].strip("|").split("|")]
    if header != LICENCE_COLUMNS:
        raise CompareError(f"{name}: the verdict table columns are {header}")
    verdicts: dict[str, dict] = {}
    for line in rows[2:]:
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != len(LICENCE_COLUMNS):
            raise CompareError(f"{name}: a verdict row has {len(cells)} cells")
        row = dict(zip(LICENCE_COLUMNS, cells, strict=True))
        slug = row["slug"]
        if slug not in slugs:
            raise CompareError(f"{name}: {slug} is not a registered candidate")
        if slug in verdicts:
            raise CompareError(f"{name}: {slug} has two rows")
        bad = [row[c] for c in CRITERIA if row[c] not in CELL_VALUES]
        if bad:
            raise CompareError(f"{name}: {slug}: values not allowed: {', '.join(bad)}")
        if row["verdict"] != expected_verdict(row):
            raise CompareError(
                f"{name}: {slug}: verdict {row['verdict']!r} does not follow from its "
                f"criteria (expected {expected_verdict(row)!r})"
            )
        verdicts[slug] = row
    missing = sorted(slugs - set(verdicts))
    if missing:
        raise CompareError(f"{name}: no verdict row for {', '.join(missing)}")
    return verdicts


def _not_passed(row: dict) -> str:
    items = [f"{c} {CRITERIA[c]}: {row[c]}" for c in CRITERIA if row[c] != "pass"]
    return "; ".join(items) or "none"


def _read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CompareError(f"{path.parent.name}/{path.name}: cannot read") from exc
    if not isinstance(data, dict):
        raise CompareError(f"{path.parent.name}/{path.name}: not a JSON object")
    return data


def _excluded_reason(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("- Reason: "):
            return _cell(_printable(_scrub(line.removeprefix("- Reason: ")), 200))
    return "reason not recorded"


def _percent(value: float) -> str:
    return f"{round(value * 100)}%"


def _with_interval(k: int, n: int) -> str:
    if not n:
        return "not defined (0 cases)"
    low, high = wilson(k, n)
    return f"{k} of {n} ({_percent(k / n)}; {_percent(low)} to {_percent(high)})"


def _positive(value) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )


def _check_run(run: dict, slug: str, revision: str, gold_sha: str, cases: int) -> None:
    """The run is this candidate's finished run on the pinned exam (BO-2)."""
    if run.get("model") != slug:
        raise CompareError(f"{slug}: run.json names model {run.get('model')!r}")
    if run.get("status") != "complete":
        raise CompareError(
            f"{slug}: run status is {run.get('status')}; only complete runs are compared"
        )
    if run.get("build_revision") != revision:
        raise CompareError(
            f"{slug}: the run used build {run.get('build_revision')}, but the registry "
            f"pins {revision}; run it again or restore the registry"
        )
    settings = run.get("settings") if isinstance(run.get("settings"), dict) else {}
    pinned = {
        "prompt_sha256": (run.get("prompt_sha256"), BAKEOFF_PROMPT_SHA256),
        "gold_sha256": (run.get("gold_sha256"), gold_sha),
        "temperature": (settings.get("temperature"), 0.0),
        "max_tokens": (settings.get("max_tokens"), MAX_TOKENS),
    }
    for key, (actual, expected) in pinned.items():
        if actual != expected:
            raise CompareError(
                f"{slug}: {key} is {actual!r}, not the same as the pinned exam "
                f"({expected!r})"
            )
    if run.get("cases_planned") != cases:
        raise CompareError(
            f"{slug}: the run planned {run.get('cases_planned')} cases; the gold set has "
            f"{cases}"
        )
    for key in ("mean_seconds_per_case", "peak_memory_gb"):
        if not _positive(run.get(key)):
            raise CompareError(f"{slug}: run.json has no usable {key}")


def _scores(folder: Path, slug: str, run: dict, gold: dict) -> Measures:
    """Score the saved answers afresh; a stored metrics.json that differs is refused."""
    m = evaluate(gold, load_outputs(folder / "outputs.jsonl"))
    stored = _read(folder / "metrics.json")
    if stored.get("measures") != metrics_json(m, run)["measures"]:
        raise CompareError(
            f"{slug}: metrics.json does not match the saved answers; run "
            "`python -m lab.evaluate` on this run again"
        )
    return m


def _raw_answers(folder: Path) -> dict:
    return {k: v.get("raw") for k, v in load_outputs(folder / "outputs.jsonl").items()}


def _repeat_lines(results_dir: Path, slugs: set[str]) -> list[str]:
    repeat_dir = results_dir.parent / f"{results_dir.name}-repeat"
    if not repeat_dir.is_dir():
        return ["- none"]
    lines = []
    for slug in sorted(p.name for p in repeat_dir.iterdir() if p.is_dir()):
        if slug not in slugs:
            lines.append(f"- {_cell(slug)}: not a registered candidate; not compared")
            continue
        try:
            same, total, _differing, _full = compare_runs(
                results_dir / slug, repeat_dir / slug
            )
            raw_a, raw_b = (
                _raw_answers(results_dir / slug),
                _raw_answers(repeat_dir / slug),
            )
        except (BakeoffError, EvaluationError) as exc:
            why = _cell(_printable(_scrub(str(exc)), 200))
            lines.append(f"- {slug}: not comparable ({why})")
            continue
        raw_same = sum(raw_a[k] == raw_b.get(k) for k in raw_a)
        lines.append(
            f"- {slug}: {same} of {total} identical labels (an unreadable answer "
            f'counts as the label "unreadable"); {raw_same} of {len(raw_a)} raw answers '
            "identical, word for word"
        )
    return lines or ["- none"]


def build_table(
    results_dir: Path = RESULTS_DIR,
    registry_path: Path = REGISTRY_PATH,
    licence_path: Path = LICENCE_PATH,
    gold_path: Path = BAKEOFF_GOLD,
) -> str:
    results_dir, registry_path = Path(results_dir), Path(registry_path)
    registry = load_registry(registry_path)  # the same checks as the runner
    info = tomllib.loads(registry_path.read_text(encoding="utf-8"))["models"]
    slugs = set(registry)
    verdicts = load_licence_verdicts(licence_path, slugs)
    gold_sha = hashlib.sha256(Path(gold_path).read_bytes()).hexdigest()
    gold = load_gold(Path(gold_path))
    rows, runs = [], {}
    for slug, entry in registry.items():
        folder = results_dir / slug
        verdict = verdicts[slug]["verdict"]
        if not (folder / "run.json").exists():
            raise CompareError(
                f"{slug}: no run and no recorded exclusion in {folder.name}/"
            )
        run = _read(folder / "run.json")
        excluded_file = (folder / "excluded.md").exists()
        if excluded_file or run.get("status") == "excluded":
            if not excluded_file or run.get("status") != "excluded":
                raise CompareError(
                    f"{slug}: run.json status and excluded.md disagree; resolve before "
                    "comparing"
                )
            reason = _excluded_reason(folder / "excluded.md")
            rows.append(f"| {slug} | excluded: {reason} | | | | | | {verdict} |")
            continue
        _check_run(run, slug, entry.revision, gold_sha, len(gold))
        m = _scores(folder, slug, run, gold)
        runs[slug] = run
        valid = m.total - m.unreadable - m.missing
        rows.append(
            f"| {slug} | {_with_interval(m.tier_correct, m.total)} | "
            f"{valid} of {m.total} | {m.answered} of {m.total} | "
            f"{_with_interval(m.answered_correct, m.answered)} | "
            f"{run['mean_seconds_per_case']} | {run['peak_memory_gb']} GB | {verdict} |"
        )
    first = next(iter(runs.values()), {})
    run_dates = ", ".join(sorted({str(r.get("run_date")) for r in runs.values()}))
    lines = [
        "# Bake-off comparison",
        "",
        "Generated by `python -m lab.compare` from the run files; do not edit by hand.",
        "",
        (
            f"Every candidate: prompt {first.get('prompt_version')} (sha256 "
            f"{BAKEOFF_PROMPT_SHA256[:12]}…), gold set {first.get('gold_version')} "
            f"(sha256 {gold_sha[:12]}…), temperature 0, at most {MAX_TOKENS} tokens, "
            f"zero-shot and untrained. Run dates: {run_dates or 'none'}. Every score "
            "below was recomputed from the saved answers."
        ),
        "",
        "How to read it:",
        "",
        (
            "- A valid record is an answer that can be read as the record and passes all "
            "its rules. Share answered counts the valid records that give a tier rather "
            "than sending the case to human review."
        ),
        (
            "- Unreadable and missing answers count as wrong and as not answered. "
            "Intervals are Wilson 95%."
        ),
        (
            "- Seconds per case depends on how long each model's answers run, including "
            f"loops cut off at {MAX_TOKENS} tokens."
        ),
        "- The licence verdict says what the licence allows, not how well the model works.",
        (
            "- Rows follow the registry's order. This table states measures only; it is "
            "not a ranking."
        ),
        "",
        (
            "| Candidate | Tier accuracy (95% interval) | Valid records | Share answered "
            "| Answered-case accuracy (95% interval) | Seconds per case | Peak memory "
            "| Licence verdict |"
        ),
        "|---|---|---|---|---|---|---|---|",
        *rows,
        "",
        "## Licence and provenance",
        "",
        (
            "From `docs/bakeoff/licence-criteria.md` (approved before any result; its "
            '"Conditions and reasons" section gives each condition in full) and '
            "`data/models.toml`."
        ),
        "",
        "| Candidate | Licence | Criteria not passed | Developer | Country | Training data |",
        "|---|---|---|---|---|---|",
    ]
    for slug in registry:
        row, values = verdicts[slug], info[slug]
        lines.append(
            f"| {slug} | {_cell(row['licence'])} | {_cell(_not_passed(row))} | "
            f"{_cell(values['developer'])} | {_cell(row['country'])} | "
            f"{_cell(values['training_data_disclosure'])} |"
        )
    lines += ["", "## Repeat runs (BO-7)", "", *_repeat_lines(results_dir, slugs)]
    declined = [
        why
        for prefix, why in DECLINED.items()
        if not any(s.startswith(prefix) for s in slugs)
    ]
    lines += ["", "## Considered and not run (BO-8)", ""]
    lines += [f"- {why}" for why in declined] or ["- none"]
    return "\n".join(lines) + "\n"


def _is_recommendation(out: Path, results_dir: Path) -> bool:
    """True for any route to recommendation.md: another case, a link, the same file."""
    if out.resolve().name.casefold() == "recommendation.md":
        return True
    target = results_dir / "recommendation.md"
    return out.exists() and target.exists() and out.samefile(target)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m lab.compare", description=__doc__.splitlines()[0]
    )
    parser.add_argument("--results", type=Path, default=RESULTS_DIR)
    parser.add_argument("--registry", type=Path, default=REGISTRY_PATH)
    parser.add_argument("--licence", type=Path, default=LICENCE_PATH)
    parser.add_argument("--gold", type=Path, default=BAKEOFF_GOLD)
    parser.add_argument("--out", type=Path, help="default: <results>/comparison.md")
    args = parser.parse_args(argv)
    out = args.out or args.results / "comparison.md"
    try:
        if _is_recommendation(out, args.results):
            raise CompareError("the comparison never writes recommendation.md")
        text = build_table(args.results, args.registry, args.licence, args.gold)
        out.write_text(text, encoding="utf-8")
    except (
        CompareError,
        BakeoffError,
        RegistryError,
        EvaluationError,
        OSError,
        ValueError,
        KeyError,
    ) as exc:
        print(f"compare: {_printable(_scrub(str(exc)), 400)}", file=sys.stderr)
        return 1
    print(f"Comparison written to {_scrub(str(out))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
