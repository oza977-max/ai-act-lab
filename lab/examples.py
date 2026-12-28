"""Training examples: loading and line building (specs-002 training-and-measurement).

P5-C01 builds the part the tracer needs: reading examples, writing training lines in
prompt-and-completion form, and checking that every line carries the exam's exact
instructions (cross-cutting ADR-024; TC-R2-TD-7-01, TC-R2-TD-7-02). Batch checks, the
mix, sectors, near-copies, spot-checks and the freeze arrive in P6-C01 to P6-C03.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from lab.prompt import CASE_CLOSE, CASE_OPEN, PLACEHOLDER, PromptError, fill
from lab.records import Record, validate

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
