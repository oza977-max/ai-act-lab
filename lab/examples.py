"""Training examples: the batch checks, loading and line building (specs-002).

    python -m lab.examples check --batch 1     which lines of a batch are kept, and why not
    python -m lab.examples sample --batch 1    ten examples for the owner to judge
    python -m lab.examples spotcheck --batch 1 the owner's verdicts, and what follows
    python -m lab.examples sectors --gold      the exam's finance share, by keyword

`check` reads `data/train/batches/batch-NN.jsonl` and never edits it: what is kept and
what is removed is worked out from the files each time, so every line ever written is
accounted for. It writes `batch-NN.report.md` beside the batch. Exam cases are compared by
script and named by id only; their text is never shown (R2-TD-8).

`build_lines` turns examples into training lines carrying the exam's exact instructions
(cross-cutting ADR-024). The spot-check rules live in `lab.spotcheck`; the mix
and the freeze arrive in P6-C03.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import sys
import tomllib
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from lab.gold import MAX_WORDS, MIN_WORDS, SPREAD, _label, record_problems
from lab.prompt import (
    CASE_CLOSE,
    CASE_OPEN,
    PLACEHOLDER,
    PromptError,
    description_problems,
    fill,
)
from lab.records import (
    REVIEW_TIER,
    TAGS,
    Record,
    _reject_duplicates,
    find_date,
    validate,
)
from lab.similarity import METHOD, closest

ROOT = Path(__file__).resolve().parent.parent
GOLD_FILE = "data/gold/gold-v2.jsonl"
SECTORS_FILE = "data/train/sectors.toml"
NEAR_COPY_FILE = "data/train/near-copy.toml"
BATCHES, BATCH_SIZE = 5, 100
SECTORS = (
    "finance", "health", "employment", "education", "public-services",
    "law-enforcement-justice", "migration-border", "retail-consumer",
    "transport-infrastructure", "media-online", "other",
)  # fmt: skip
FIELDS = (
    "id", "description", "group", "record", "tags", "sector", "batch", "written_by",
    "never_train",
)  # fmt: skip
# Every removed line gets the first of these that applies.
REASONS = (
    "malformed", "review-without-article", "length", "date", "near-copy", "surplus",
)  # fmt: skip
_ID = re.compile(r"TD-[0-9]{4}")
# (whole line, learning part) in tokens, for each example.
Lengths = Callable[[list[dict]], list[tuple[int, int]]]

REQUIRED = ("id", "description", "record")


class ExampleError(Exception):
    """An example or a training line that cannot be used."""


def load_examples(path: Path) -> list[dict]:
    """Read example rows; every row needs an id, a description and a valid record."""
    rows, seen = [], set()
    text = Path(path).read_text(encoding="utf-8")
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ExampleError(
                f"{Path(path).name}: line {number} is not valid JSON"
            ) from exc
        if not isinstance(row, dict) or any(k not in row for k in REQUIRED):
            raise ExampleError(
                f"{Path(path).name}: line {number} needs {', '.join(REQUIRED)}"
            )
        ident = row["id"]
        if not isinstance(ident, str) or ident in seen:
            raise ExampleError(
                f"{Path(path).name}: line {number}: missing or duplicate id"
            )
        try:
            problems = validate(Record.from_json(row["record"]))
        except (KeyError, TypeError, ValueError) as exc:
            problems = [str(exc)]
        if problems:
            raise ExampleError(f"{ident}: record {'; '.join(problems)}")
        seen.add(ident)
        rows.append(row)
    if not rows:
        raise ExampleError(f"{Path(path).name}: no examples")
    return rows


def completion_text(record: dict) -> str:
    """The answer a training line teaches: the record's JSON, in the record's field order."""
    return json.dumps(Record.from_json(record).to_json(), ensure_ascii=False)


def _write(path: Path, lines: list[dict]) -> str:
    data = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    path.write_text(data, encoding="utf-8")
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def build_lines(
    rows: list[dict], prompt_text: str, out_dir: Path, valid_ids: set[str]
) -> dict[str, str]:
    """Write train.jsonl and valid.jsonl ({id, prompt, completion}); return their sha256.

    `prompt` is the raw user message the runner sends (the exam prompt with the case);
    the chat template is applied later by the training child (ADR-024).
    """
    unknown = set(valid_ids) - {r["id"] for r in rows}
    if unknown:
        raise ExampleError(
            f"validation ids not among the examples: {', '.join(sorted(unknown))}"
        )
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    split: dict[str, list[dict]] = {"train": [], "valid": []}
    for row in rows:
        try:
            filled = fill(prompt_text, row["description"])
        except PromptError as exc:
            raise ExampleError(f"{row['id']}: {exc}") from exc
        line = {
            "id": row["id"],
            "prompt": filled,
            "completion": completion_text(row["record"]),
        }
        split["valid" if row["id"] in valid_ids else "train"].append(line)
    return {
        name: _write(out_dir / f"{name}.jsonl", lines) for name, lines in split.items()
    }


def instruction_fingerprint(filled_prompt: str, prompt_text: str) -> str:
    """sha256 of a line's instructions: its prompt with the case put back to the placeholder."""
    start = filled_prompt.find(CASE_OPEN)
    end = filled_prompt.rfind(CASE_CLOSE)
    t_start, t_end = prompt_text.find(CASE_OPEN), prompt_text.rfind(CASE_CLOSE)
    if start < 0 or end < start or t_start < 0:
        return hashlib.sha256(filled_prompt.encode("utf-8")).hexdigest()
    template_case = prompt_text[t_start + len(CASE_OPEN) : t_end]
    restored = (
        filled_prompt[: start + len(CASE_OPEN)] + template_case + filled_prompt[end:]
    )
    return hashlib.sha256(restored.encode("utf-8")).hexdigest()


def check_lines(path: Path, prompt_text: str) -> list[str]:
    """Every line whose instructions differ from the exam prompt, by line number."""
    if PLACEHOLDER not in prompt_text:
        raise ExampleError("the exam prompt has no case placeholder")
    expected = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()
    problems = []
    for number, raw in enumerate(
        Path(path).read_text(encoding="utf-8").splitlines(), start=1
    ):
        try:
            line = json.loads(raw)
            text = line["prompt"]
        except (json.JSONDecodeError, KeyError, TypeError):
            problems.append(f"line {number}: not a prompt-and-completion line")
            continue
        if instruction_fingerprint(text, prompt_text) != expected:
            problems.append(
                f"line {number} ({line.get('id')}): instruction fingerprint differs from the exam prompt"
            )
    return problems


# ---------- settings and sectors (ADR-014, ADR-015) ----------


def load_threshold(path: Path) -> float:
    """The near-copy threshold, fixed before the first batch."""
    settings = _toml(path)
    value = settings.get("threshold")
    if (
        settings.get("method") != METHOD
        or type(value) is not float
        or not 0 < value < 1
    ):
        raise ExampleError(
            f'{path.name}: needs method = "{METHOD}" and a threshold between 0 and 1'
        )
    return value


def load_sectors(path: Path) -> dict[str, list[str]]:
    """Sector id -> keywords, for exactly the fixed sector ids."""
    sectors = _toml(path)
    if set(sectors) != set(SECTORS) or not all(
        isinstance(words, list) and all(isinstance(w, str) and w.strip() for w in words)
        for words in sectors.values()
    ):
        raise ExampleError(
            f"{path.name}: needs a keyword list for each of {', '.join(SECTORS)}"
        )
    return sectors


def finance_share(texts: list[str], sectors: dict[str, list[str]]) -> float:
    """The share of texts holding a finance keyword, as a whole word in any letter case."""
    if not texts:
        raise ExampleError("no texts to measure a finance share on")
    words = "|".join(re.escape(w) for w in sectors["finance"])
    pattern = re.compile(rf"(?<!\w)(?:{words})(?!\w)", re.IGNORECASE)
    return sum(bool(pattern.search(t)) for t in texts) / len(texts)


def _toml(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ExampleError(f"no settings file {path.name}") from exc
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ExampleError(f"{path.name}: not valid TOML ({exc})") from exc


def _exam_texts(root: Path) -> dict[str, str]:
    """Exam id -> description, for comparing by script only. Never print the values."""
    path = root / GOLD_FILE
    if not path.is_file():
        raise ExampleError(f"no exam file {GOLD_FILE}")
    lines = path.read_text(encoding="utf-8").split("\n")
    cases = [json.loads(line) for line in lines if line.strip()]
    if not cases:
        raise ExampleError(f"{GOLD_FILE}: no cases")
    return {case["id"]: case["description"] for case in cases}


# ---------- checking a batch (ADR-016) ----------


@dataclass(frozen=True)
class Removal:
    line: int
    id: str | None
    reason: str
    detail: str


@dataclass
class BatchResult:
    batch: int
    written: int = 0
    kept: list[dict] = field(default_factory=list)
    removed: list[Removal] = field(default_factory=list)
    lengths: dict[str, tuple[int, int]] = field(default_factory=dict)
    closest_exam: tuple[str, str, float] | None = None  # example, exam case, score
    closest_pair: tuple[str, str, float] | None = (
        None  # example, earlier example, score
    )


def batch_path(root: Path, batch: int) -> Path:
    return root / "data" / "train" / "batches" / f"batch-{batch:02d}.jsonl"


def _text_problems(text: object) -> list[str]:
    """Why a text would break a training line: delimiters, control tokens, line breaks."""
    problems = description_problems(text)
    if isinstance(text, str) and text.splitlines() not in ([], [text]):
        problems.append("contains a line break")
    return problems


def _record_texts(record: dict) -> list[str]:
    values = [v for v in record.values() if isinstance(v, str)]
    return [*values, *(a for a in record["articles"] if isinstance(a, str))]


def _malformed(row: object, batch: int) -> list[str]:
    """Every rule of the example's shape, labels and record that the line breaks."""
    if not isinstance(row, dict):
        return ["not a JSON object"]
    problems = [f"missing field: {k}" for k in FIELDS if k not in row]
    problems += [f"unknown field: {k!a}" for k in row if k not in FIELDS]
    if problems:
        return problems
    try:
        json.dumps(row, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        return ["holds a character that is not valid Unicode"]
    if not isinstance(row["id"], str) or not _ID.fullmatch(row["id"]):
        problems.append("id must look like TD-0001")
    if type(row["batch"]) is not int or row["batch"] != batch:
        problems.append(f"batch must be {batch}")
    if row["written_by"] != "claude":
        problems.append("written_by must be claude")
    if row["never_train"] is not False:
        problems.append("never_train must be false")
    if row["sector"] not in SECTORS:
        problems.append("sector is not one of the fixed sector ids")
    tags = row["tags"]
    if (
        not isinstance(tags, list)
        or not all(isinstance(t, str) and t in TAGS for t in tags)
        or len(set(tags)) != len(tags)
    ):
        problems.append(f"tags must be a list without repeats, from {', '.join(TAGS)}")
    problems += [f"description {p}" for p in _text_problems(row["description"])]
    record = row["record"]
    if not isinstance(record, dict):
        return [*problems, "record is not an object"]
    if missing := [k for k in Record.__dataclass_fields__ if k not in record]:
        return [*problems, *(f"record: missing field: {k}" for k in missing)]
    if found := record_problems(record):
        return [*problems, *(f"record: {p}" for p in found)]
    problems += [
        f"record: a text {p}" for t in _record_texts(record) for p in _text_problems(t)
    ]
    if not isinstance(row["group"], str) or row["group"] not in SPREAD:
        problems.append(f"group must be one of {', '.join(SPREAD)}")
    elif row["group"] != _label(record):
        problems.append(
            f"group {row['group']} does not match the record ({_label(record)})"
        )
    return problems


def _words(row: dict) -> int:
    return len(row["description"].split())


def _early_problem(row: object, batch: int, seen: set[str]) -> tuple[str, str] | None:
    """(reason, detail) for the checks that need no tokenizer and no other text."""
    if problems := _malformed(row, batch):
        return "malformed", "; ".join(problems)
    if row["id"] in seen:
        return "malformed", f"id {row['id']} is already used by an earlier line"
    if row["record"]["tier"] == REVIEW_TIER and not row["record"]["articles"]:
        return "review-without-article", "no article in play: name at least one"
    if not MIN_WORDS <= _words(row) <= MAX_WORDS:
        return "length", f"{_words(row)} words; it needs {MIN_WORDS} to {MAX_WORDS}"
    return None


def _date_in(row: dict) -> str | None:
    for text in (row["description"], *_record_texts(row["record"])):
        if date := find_date(text):
            return date
    return None


def _token_ceiling() -> int:
    from lab.train import SETTINGS  # the training settings own the number (ADR-010)

    return SETTINGS["max_tokens"]


def _parse(line: str) -> tuple[object, str | None]:
    """(row, why it cannot be read). A repeated key is refused, as in a model's answer."""
    try:
        return json.loads(line, object_pairs_hook=_reject_duplicates), None
    except (ValueError, RecursionError) as exc:
        return None, f"not valid JSON ({exc.__class__.__name__})"


def check_batches(
    root: Path, upto: int, lengths: Lengths | None = None
) -> list[BatchResult]:
    """What is kept and removed in batches 1 to `upto`, in writing order. Edits nothing."""
    threshold = load_threshold(root / NEAR_COPY_FILE)
    exam, ceiling = _exam_texts(root), _token_ceiling()
    lengths = lengths or line_lengths
    seen: set[str] = set()
    kept_texts: dict[str, str] = {}
    results = []
    for batch in range(1, upto + 1):
        path = batch_path(root, batch)
        if not path.is_file():
            raise ExampleError(
                f"no batch file {path.name}: batches are checked in order"
            )
        result = BatchResult(batch)
        candidates: list[tuple[int, dict]] = []
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise ExampleError(f"{path.name}: not UTF-8 text") from exc
        # Split on newlines only: other Unicode line breaks are text, and are refused above.
        for number, line in enumerate(text.split("\n"), 1):
            if not line.strip():
                continue
            result.written += 1
            row, unreadable = _parse(line)
            problem = (
                ("malformed", unreadable)
                if unreadable
                else _early_problem(row, batch, seen)
            )
            ident = row.get("id") if isinstance(row, dict) else None
            ident = ident if isinstance(ident, str) and _ID.fullmatch(ident) else None
            if ident:
                seen.add(ident)
            if problem:
                result.removed.append(Removal(number, ident, *problem))
            else:
                candidates.append((number, row))
        measured = lengths([row for _, row in candidates]) if candidates else []
        for (number, row), (total, learning) in zip(candidates, measured, strict=True):
            near_exam = closest(row["description"], exam)
            near_kept = closest(row["description"], kept_texts)
            if total > ceiling:
                problem = (
                    "length",
                    f"{total} tokens as a training line; at most {ceiling}",
                )
            elif date := _date_in(row):
                problem = "date", f"date found: {date}"
            elif near := next(
                (n for n in (near_exam, near_kept) if n and n[1] > threshold), None
            ):
                problem = (
                    "near-copy",
                    f"too close to {near[0]} (score {near[1]:.2f}, threshold {threshold})",
                )
            elif len(result.kept) == BATCH_SIZE:
                problem = "surplus", f"the batch already has its {BATCH_SIZE}"
            else:
                result.kept.append(row)
                result.lengths[row["id"]] = (total, learning)
                kept_texts[row["id"]] = row["description"]
                result.closest_exam = _closer(result.closest_exam, row["id"], near_exam)
                result.closest_pair = _closer(result.closest_pair, row["id"], near_kept)
                continue
            result.removed.append(Removal(number, row["id"], *problem))
        result.removed.sort(key=lambda r: r.line)
        results.append(result)
    return results


def _closer(best, ident: str, found: tuple[str, float] | None):
    if found is None or (best and best[2] >= found[1]):
        return best
    return (ident, *found)


# ---------- the tokens of a line, as training will see them (FN-001) ----------


@lru_cache(maxsize=1)
def _exam_tokenizer():
    """(tokenizer, template, prompt text, instruction tokens). Reads no model weights."""
    from huggingface_hub import snapshot_download
    from mlx_lm.utils import load_tokenizer

    from lab.bakeoff import BAKEOFF_PROMPT, BAKEOFF_PROMPT_SHA256, load_registry
    from lab.train import MODEL
    from lab.trainchild import fixed_prefix

    data = BAKEOFF_PROMPT.read_bytes()
    if hashlib.sha256(data).hexdigest() != BAKEOFF_PROMPT_SHA256:
        raise ExampleError(f"{BAKEOFF_PROMPT.name} is not the pinned exam prompt")
    entry = load_registry().get_entry(MODEL)
    try:
        folder = snapshot_download(
            entry.repo, revision=entry.revision, local_files_only=True
        )
    except Exception as exc:
        raise ExampleError(
            f"the tokenizer of {MODEL} is not on this Mac; run the memory test once first"
        ) from exc
    tokenizer = load_tokenizer(Path(folder))
    text = data.decode("utf-8")
    return (
        tokenizer,
        entry.template,
        text,
        fixed_prefix(tokenizer, entry.template, text),
    )


def line_lengths(rows: list[dict]) -> list[tuple[int, int]]:
    """(whole line, learning part) in tokens: the training child's own tokens."""
    from lab.trainchild import Line, line_ids

    tokenizer, template, prompt_text, prefix = _exam_tokenizer()
    out = []
    for row in rows:
        ids, start = line_ids(
            tokenizer, template, fill(prompt_text, row["description"]),
            completion_text(row["record"]), prefix,
        )  # fmt: skip
        line = Line(row["id"], ids, start)
        out.append((len(ids), line.learning_tokens(len(prefix))))
    return out


# ---------- the batch report ----------


def progress(kept: int) -> str:
    """How far the training set is from its 500 examples (R2-TD-1)."""
    target = BATCHES * BATCH_SIZE
    state = "complete" if kept == target else "not complete"
    return f"{kept} of {target}; {state}"


def _cell(text: object) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def _pair(pair: tuple[str, str, float] | None) -> str:
    return (
        f"{pair[0]} and {pair[1]}, score {pair[2]:.2f}" if pair else "none to compare"
    )


def report_text(results: list[BatchResult], threshold: float) -> str:
    """The Markdown report on the last batch in `results`. Names exam cases by id only."""
    last = results[-1]
    counts = Counter(r.reason for r in last.removed)
    out = [
        f"# Batch {last.batch:02d}: check report",
        "",
        "Written by `python -m lab.examples check`; not edited by hand.",
        "",
        f"- Written: {last.written}",
        f"- Kept: {len(last.kept)}",
        f"- Removed: {len(last.removed)}",
        f"- Training set, batches 1 to {last.batch}: {progress(sum(len(r.kept) for r in results))}",
        "",
        "| Reason | Removed |",
        "|---|---|",
        *(f"| {reason} | {counts[reason]} |" for reason in REASONS),
        "",
        "## Near-copies",
        "",
        f"A score above {threshold} is a near-copy (`{NEAR_COPY_FILE}`).",
        "",
        f"- Closest exam pair among the kept: {_pair(last.closest_exam)}",
        f"- Closest pair of examples among the kept: {_pair(last.closest_pair)}",
    ]
    if last.removed:
        out += [
            "",
            "## Removed lines",
            "",
            "| Line | Id | Reason | Why |",
            "|---|---|---|---|",
        ]
        out += [
            f"| {r.line} | {r.id or 'none'} | {r.reason} | {_cell(r.detail)} |"
            for r in last.removed
        ]
    if last.lengths:
        learning = [n for _, n in last.lengths.values()]
        out += [
            "",
            "## Length of the learning part",
            "",
            "Tokens the model learns from: the case, the end of the prompt and the answer. Memory",
            "use follows this number.",
            "",
            f"- Shortest {min(learning)}, middle {statistics.median(learning):g}, longest {max(learning)}",
            f"- Longest whole line: {max(t for t, _ in last.lengths.values())} tokens; the ceiling is {_token_ceiling()}",
            "",
            "| Id | Tokens |",
            "|---|---|",
            *(
                f"| {ident} | {n} |"
                for ident, (_, n) in sorted(
                    last.lengths.items(), key=lambda item: (-item[1][1], item[0])
                )
            ),
        ]
    return "\n".join(out) + "\n"


def write_report(root: Path, results: list[BatchResult]) -> Path:
    """Write the report on the last batch in `results` beside its batch file."""
    text = report_text(results, load_threshold(root / NEAR_COPY_FILE))
    report = batch_path(root, results[-1].batch).with_suffix(".report.md")
    report.write_text(text, encoding="utf-8")
    return report


def check(root: Path, batch: int, lengths: Lengths | None = None) -> int:
    """Check one batch, write its report, and say what is still to write."""
    from lab.spotcheck import refuse_if_stopped

    refuse_if_stopped(root)
    results = check_batches(root, batch, lengths)
    report = write_report(root, results)
    last = results[-1]
    kept = len(last.kept)
    print(
        f"batch {batch:02d}: written {last.written}; kept {kept}; removed {len(last.removed)}"
    )
    for reason, count in Counter(r.reason for r in last.removed).items():
        print(f"  {reason}: {count}")
    print(f"report: {report.relative_to(root)}")
    if kept < BATCH_SIZE:
        print(
            f"not finished: write {BATCH_SIZE - kept} more, as new lines with new ids "
            "(removed lines stay in the file, so they stay counted)"
        )
    return 0 if kept == BATCH_SIZE else 1


def exam_sectors(root: Path) -> int:
    """Print the exam's finance share. The script reads the cases; nobody else does."""
    texts = list(_exam_texts(root).values())
    share = finance_share(texts, load_sectors(root / SECTORS_FILE))
    print(
        f"exam finance share: {round(share * len(texts))} of {len(texts)} cases ({share:.0%}), "
        f"counted by script with the finance keywords in {SECTORS_FILE}"
    )
    return 0


def main(
    argv: list[str] | None = None, root: Path = ROOT, lengths: Lengths | None = None
) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m lab.examples", description=__doc__.split("\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser(
        "check", help="which lines of a batch are kept, and why not"
    )
    p.add_argument("--batch", type=int, choices=range(1, BATCHES + 1), required=True)
    p = commands.add_parser("sample", help="draw ten examples for the owner to judge")
    p.add_argument("--batch", type=int, choices=range(1, BATCHES + 1), required=True)
    p.add_argument(
        "--fix", help="after a rewrite: what caused the errors, what changed"
    )
    p = commands.add_parser("spotcheck", help="read the owner's verdicts")
    p.add_argument("--batch", type=int, choices=range(1, BATCHES + 1), required=True)
    p.add_argument(
        "--decision",
        choices=("rewrite", "accept"),
        help="the owner's, for a stopped batch",
    )
    p.add_argument("--why", help="the owner's reason for the decision")
    p = commands.add_parser("sectors", help="the finance share, by keyword")
    p.add_argument(
        "--gold", action="store_true", required=True, help="measure the exam"
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            return check(root, args.batch, lengths)
        if args.command in ("sample", "spotcheck"):
            from lab import spotcheck

            if args.command == "sample":
                return spotcheck.sample(root, args.batch, args.fix, lengths)
            return spotcheck.spotcheck(
                root, args.batch, args.decision, args.why, lengths
            )
        return exam_sectors(root)
    except ExampleError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # `lab.spotcheck` imports this module by name: run that copy, so both share one ExampleError.
    from lab.examples import main as run

    sys.exit(run())
