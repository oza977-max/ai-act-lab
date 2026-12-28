"""The owner's spot-check of each batch of examples (R2-TD-10, ADR-016).

    python -m lab.examples sample --batch 1       draw 10 examples and write the owner's sheet
    python -m lab.examples spotcheck --batch 1    read the owner's verdicts and apply the rule

One file per batch, `data/train/spotcheck/batch-NN.json`, holds the whole story: every draw
with its seed, the verdicts, the corrections and the owner's decisions. Its status says what
may happen next:

    sampled -> accepted                 nothing wrong
    sampled -> correcting -> accepted   one wrong, corrected in place
    sampled -> rewrite -> sampled       two or more wrong: a new batch, ten fresh examples
    sampled -> stopped                  a rewritten batch failed too: the owner decides
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import io
import json
import os
import random
from pathlib import Path

from lab.examples import (
    BATCH_SIZE,
    BATCHES,
    BatchResult,
    ExampleError,
    Lengths,
    _parse,
    batch_path,
    check_batches,
    write_report,
)
from lab.gold import (
    GoldError,
    _escape,
    _unescape,
    normalise_text,
    read_table,
    record_to_cells,
)

SAMPLE = 10
COLUMNS = ("id", "description", "record", "verdict", "cause", "note")
# A corrected line may change its answer and the labels that follow from it, nothing else.
CORRECTABLE = {"record", "group", "tags"}


def seed_for(batch: int, round_: int) -> int:
    """2101 for batch 1's first draw, 2201 for its second."""
    return 2100 + batch + 100 * (round_ - 1)


def draw(ids: list[str], seed: int, exclude: set[str]) -> list[str]:
    """Ten ids at random. The same ids, seed and exclusions always give the same ten."""
    return random.Random(seed).sample(sorted(set(ids) - exclude), SAMPLE)


# ---------- files ----------


def _folder(root: Path) -> Path:
    return root / "data" / "train" / "spotcheck"


def _state_path(root: Path, batch: int) -> Path:
    return _folder(root) / f"batch-{batch:02d}.json"


def _sheet_path(root: Path, batch: int, round_: int) -> Path:
    name = f"batch-{batch:02d}" + ("" if round_ == 1 else f".round-{round_}")
    return _folder(root) / f"{name}.csv"


def _rejected_path(root: Path, batch: int, round_: int) -> Path:
    return batch_path(root, batch).with_suffix(f".rejected-{round_}.jsonl")


def load_state(root: Path, batch: int) -> dict | None:
    """The batch's spot-check record, or None before its first draw."""
    path = _state_path(root, batch)
    if not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        state["status"], state["rounds"][-1]["ids"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ExampleError(f"{path.name}: not a spot-check record") from exc
    return state


def _save(root: Path, state: dict) -> None:
    path = _state_path(root, state["batch"])
    temporary = path.with_suffix(".json.tmp")
    data = json.dumps(state, ensure_ascii=False, indent=2) + "\n"
    temporary.write_text(data, encoding="utf-8")
    os.replace(temporary, path)


def _batch_bytes(root: Path, batch: int) -> bytes:
    path = batch_path(root, batch)
    if not path.is_file():
        raise ExampleError(f"no batch file {path.name}")
    return path.read_bytes()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _command(name: str, batch: int) -> str:
    return f"python -m lab.examples {name} --batch {batch}"


def refuse_if_stopped(root: Path) -> None:
    """After a second failure no batch is written, checked or sampled until the owner decides.

    First finishes setting a rejected batch aside, if that was cut off halfway.
    """
    for batch in range(1, BATCHES + 1):
        state = load_state(root, batch)
        if state and state["status"] == "rewrite":
            _set_aside(root, state)
        if state and state["status"] == "stopped":
            raise ExampleError(
                f"batch {batch:02d} failed its spot-check twice and is stopped: the owner "
                f"decides first, with `{_command('spotcheck', batch)} "
                '--decision rewrite|accept --why "..."`'
            )


# ---------- the draw ----------


def _finished(root: Path, batch: int, lengths: Lengths | None) -> list[BatchResult]:
    results = check_batches(root, batch, lengths)
    kept = len(results[-1].kept)
    if kept != BATCH_SIZE:
        raise ExampleError(
            f"batch {batch:02d} has {kept} good examples; it needs {BATCH_SIZE}"
        )
    return results


def _refuse_reuse(root: Path, state: dict, kept: list[dict]) -> None:
    """A rewritten batch takes nothing from the batches it replaces."""
    ids, texts = set(), set()
    for round_ in range(1, len(state["rounds"]) + 1):
        path = _rejected_path(root, state["batch"], round_)
        if not path.is_file():
            raise ExampleError(f"no rejected batch {path.name} to compare with")
        for line in path.read_text(encoding="utf-8").split("\n"):
            try:
                row = json.loads(line)
                ident, text = row["id"], normalise_text(row["description"])
            except (ValueError, KeyError, TypeError, RecursionError):
                continue  # it was never a usable example
            ids.add(ident)
            texts.add(text)
    if reused := [
        r["id"]
        for r in kept
        if r["id"] in ids or normalise_text(r["description"]) in texts
    ]:
        raise ExampleError(
            f"{len(reused)} examples come from the rejected batch (first: {reused[0]}); "
            "a rewrite needs new cases with new ids"
        )


def _record_cell(record: dict) -> str:
    """The answer as the owner reads it: one `name: value` a line, empty fields left out."""
    return "\n".join(f"{k}: {v}" for k, v in record_to_cells(record).items() if v)


def _write_sheet(path: Path, rows: list[dict]) -> None:
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    writer.writerow(COLUMNS)
    for row in rows:
        cells = (row["id"], row["description"], _record_cell(row["record"]))
        writer.writerow([*map(_escape, cells), "", "", ""])
    data = text.getvalue().encode("utf-8")
    if path.exists():
        if path.read_bytes() == data:
            return  # a draw cut off before it was recorded; nobody has written in it
        raise ExampleError(
            f"{path.name} already exists and may hold the owner's verdicts; rename it to "
            "keep it, then run this again"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".csv.tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def sample(root: Path, batch: int, fix: str | None, lengths: Lengths | None) -> int:
    """Draw ten examples from a finished batch and write the owner's sheet."""
    refuse_if_stopped(root)
    fix = (fix or "").strip()
    state = load_state(root, batch)
    if state is None:
        if fix:
            raise ExampleError("--fix is only for a batch rewritten after a failure")
        state = {"batch": batch, "status": None, "rounds": [], "corrections": [], "owner_decisions": []}  # fmt: skip
    elif state["status"] != "rewrite":
        raise ExampleError(
            f"batch {batch:02d} already has its sample (status: {state['status']})"
        )
    for earlier in range(1, batch):  # a rewrite there could remove examples here
        if (load_state(root, earlier) or {}).get("status") != "accepted":
            raise ExampleError(f"batch {earlier:02d} must be accepted first")
    results = _finished(root, batch, lengths)
    kept = {r["id"]: r for r in results[-1].kept}
    if state["rounds"]:
        _refuse_reuse(root, state, list(kept.values()))
        if not fix:
            raise ExampleError(
                'say what caused the errors and how it was fixed: --fix "..."'
            )
    round_ = len(state["rounds"]) + 1
    seed = seed_for(batch, round_)
    ids = draw(list(kept), seed, {i for r in state["rounds"] for i in r["ids"]})
    sheet = _sheet_path(root, batch, round_)
    _write_sheet(sheet, [kept[i] for i in ids])
    write_report(root, results)
    entry = {"round": round_, "seed": seed, "ids": ids, "sheet": sheet.name}
    entry["batch_sha256"] = _sha(_batch_bytes(root, batch))
    if fix:
        entry["fix"] = fix
    state["rounds"].append(entry)
    state["status"] = "sampled"
    _save(root, state)
    print(f"batch {batch:02d}: {SAMPLE} of {BATCH_SIZE} drawn with seed {seed}")
    print(f"sheet: {sheet.relative_to(root)}")
    print(
        "for each row write right or wrong in `verdict`; for a wrong one, say why in `cause`"
    )
    print(f"then run: {_command('spotcheck', batch)}")
    return 0


# ---------- the verdicts ----------


def _verdicts(root: Path, state: dict, kept: dict[str, dict]) -> list[dict]:
    """The owner's ten verdicts in the order drawn, or every reason the sheet cannot be used."""
    round_ = state["rounds"][-1]
    path = _folder(root) / round_["sheet"]
    try:
        rows = read_table(path, COLUMNS)
    except GoldError as exc:
        raise ExampleError(str(exc).replace(str(path), path.name)) from exc
    rows = [{k: _unescape(v).strip() for k, v in row.items()} for row in rows]
    found = [row["id"] for row in rows]
    if sorted(found) != sorted(round_["ids"]):
        strange = sorted(set(found) - set(round_["ids"]))
        raise ExampleError(
            f"{path.name}: needs each of the {SAMPLE} drawn examples exactly once; "
            f"it has {len(found)} rows"
            + (f", with unknown ids {', '.join(strange)}" if strange else "")
        )
    problems = []
    for row in rows:
        example, verdict = kept[row["id"]], row["verdict"].lower()
        shown = (example["description"], _record_cell(example["record"]))
        if tuple(map(normalise_text, shown)) != tuple(
            normalise_text(row[k]) for k in ("description", "record")
        ):
            problems.append(
                f"{row['id']}: the description or the record was changed in the sheet"
            )
        if not verdict:
            problems.append(f"{row['id']}: no verdict yet")
        elif verdict not in ("right", "wrong"):
            problems.append(f"{row['id']}: the verdict must be right or wrong")
        elif verdict == "wrong" and not row["cause"]:
            problems.append(f"{row['id']}: marked wrong; say why in the cause column")
        row["verdict"] = verdict
    if problems:
        raise ExampleError(f"{path.name}:\n  " + "\n  ".join(problems))
    by_id = {row["id"]: row for row in rows}
    return [
        {"id": i, **{k: by_id[i][k] for k in ("verdict", "cause", "note")}}
        for i in round_["ids"]
    ]


def _without(data: bytes, idents: set[str]) -> tuple[dict[str, dict], str]:
    """(the lines holding those ids, a fingerprint of all the other lines in order)."""
    rows: dict[str, dict] = {}
    others = []
    for line in data.decode("utf-8", errors="replace").split("\n"):
        row, _ = _parse(line)
        ident = row.get("id") if isinstance(row, dict) else None
        # The kept line is always the first with its id; a later one is a removed repeat.
        if isinstance(ident, str) and ident in idents and ident not in rows:
            rows[ident] = row
            line = ident
        others.append(line)
    return rows, _sha("\n".join(others).encode("utf-8"))


def _accept(state: dict, data: bytes) -> None:
    state["status"] = "accepted"
    state["accepted_sha256"] = _sha(data)


def _set_aside(root: Path, state: dict) -> None:
    """Rename a rejected batch and its report. Does only what is still to be done."""
    round_ = len(state["rounds"])
    source = batch_path(root, state["batch"])
    target = _rejected_path(root, state["batch"], round_)
    if not target.exists() and source.is_file():
        if _sha(source.read_bytes()) != state["rounds"][-1]["batch_sha256"]:
            raise ExampleError(
                f"{source.name} is not the batch that was rejected, and {target.name} is "
                f"missing: move the new file away, put the rejected batch back as "
                f"{source.name}, then run this again"
            )
        source.rename(target)
    report, kept = (p.with_suffix(".report.md") for p in (source, target))
    if report.is_file() and not kept.exists():
        report.rename(kept)


def _reject(root: Path, state: dict) -> None:
    """Record the rejection first, then set the batch aside, so that it can be finished later."""
    target = _rejected_path(root, state["batch"], len(state["rounds"]))
    if target.exists():
        raise ExampleError(f"{target.name} already exists")
    state["status"] = "rewrite"
    state.pop("to_correct", None)
    state.pop("others_sha256", None)
    _save(root, state)
    _set_aside(root, state)


def _say_correct(state: dict) -> None:
    batch = state["batch"]
    print(f"batch {batch:02d}: correct these answers in the batch file, nothing else:")
    for item in state["to_correct"]:
        print(f"  {item['id']}: {item['cause']}")
    print(f"then run: {_command('spotcheck', batch)}")


def _say_rewrite(state: dict) -> None:
    batch = state["batch"]
    print(f"batch {batch:02d}: rewrite the whole batch, with new cases and new ids")
    print(f'then run: {_command("sample", batch)} --fix "what caused it, what changed"')


def _judge(root: Path, state: dict, lengths: Lengths | None) -> int:
    """Read the sheet and apply the rule: 0 wrong, 1 wrong, or 2 and more."""
    batch, round_ = state["batch"], state["rounds"][-1]
    data = _batch_bytes(root, batch)
    if _sha(data) != round_["batch_sha256"]:
        raise ExampleError(
            f"batch {batch:02d} has changed since its sample was drawn; put it back as it was"
        )
    kept = {r["id"]: r for r in _finished(root, batch, lengths)[-1].kept}
    if lost := [i for i in round_["ids"] if i not in kept]:
        raise ExampleError(
            f"{', '.join(lost)} no longer pass the checks: an earlier batch or a setting changed"
        )
    round_["verdicts"] = _verdicts(root, state, kept)
    round_["checked_on"] = datetime.date.today().isoformat()
    wrong = [v for v in round_["verdicts"] if v["verdict"] == "wrong"]
    round_["wrong"] = len(wrong)
    if not wrong:
        _accept(state, data)
        _save(root, state)
        print(f"batch {batch:02d}: accepted; all {SAMPLE} right")
        return 0
    rows, others = _without(data, {v["id"] for v in wrong})
    state["to_correct"] = [
        {"id": v["id"], "cause": v["cause"], "before": rows[v["id"]]} for v in wrong
    ]
    state["others_sha256"] = others
    print(f"batch {batch:02d}: {len(wrong)} of {SAMPLE} wrong")
    if len(wrong) == 1:
        state["status"] = "correcting"
    elif round_["round"] == 1:
        _reject(root, state)
    else:
        state["status"] = "stopped"
    _save(root, state)
    if state["status"] == "correcting":
        _say_correct(state)
    elif state["status"] == "rewrite":
        _say_rewrite(state)
    else:
        print("writing is stopped: a rewritten batch failed too, so the owner decides:")
        print(f'  {_command("spotcheck", batch)} --decision rewrite|accept --why "..."')
    return 1


def _corrected(root: Path, state: dict, lengths: Lengths | None) -> int:
    """Accept the batch once exactly the wrong answers have been changed."""
    batch, items = state["batch"], state["to_correct"]
    data = _batch_bytes(root, batch)
    rows, others = _without(data, {item["id"] for item in items})
    if others != state["others_sha256"]:
        raise ExampleError(
            f"batch {batch:02d}: other lines changed too, or a line can no longer be read; "
            f"only {', '.join(i['id'] for i in items)} may change"
        )
    for item in items:
        before, after = item["before"], rows[item["id"]]
        changed = {
            k for k in before.keys() | after.keys() if before.get(k) != after.get(k)
        }
        if "record" not in changed:
            raise ExampleError(f"{item['id']}: its answer has not changed yet")
        if extra := changed - CORRECTABLE:
            raise ExampleError(
                f"{item['id']}: only the answer may be corrected, not {', '.join(sorted(extra))}"
            )
    results = _finished(root, batch, lengths)
    kept = {r["id"] for r in results[-1].kept}
    if lost := [i["id"] for i in items if i["id"] not in kept]:
        raise ExampleError(
            f"{', '.join(lost)}: the corrected line fails the checks; run `check`"
        )
    state["corrections"] += [{**item, "after": rows[item["id"]]} for item in items]
    del state["to_correct"], state["others_sha256"]
    _accept(state, data)
    write_report(root, results)
    _save(root, state)
    print(f"batch {batch:02d}: accepted; {len(items)} corrected")
    return 0


def _decide(root: Path, state: dict, decision: str, why: str) -> int:
    """Record what the owner decided about a stopped batch, and act on it."""
    data = _batch_bytes(root, state["batch"])
    if _sha(data) != state["rounds"][-1]["batch_sha256"]:
        raise ExampleError(
            f"batch {state['batch']:02d} has changed since its sample was drawn; "
            "put it back as it was"
        )
    state["owner_decisions"].append(
        {
            "round": len(state["rounds"]),
            "decision": decision,
            "why": why,
            "decided_on": datetime.date.today().isoformat(),
        }
    )
    if decision == "rewrite":
        _reject(root, state)
        _say_rewrite(state)
    else:
        state["status"] = "correcting"
        _save(root, state)
        _say_correct(state)
    return 1  # recorded, and the batch is not accepted yet


def spotcheck(
    root: Path,
    batch: int,
    decision: str | None,
    why: str | None,
    lengths: Lengths | None,
) -> int:
    """Move the batch one step on. Exit code 0 only when it is accepted."""
    state = load_state(root, batch)
    if state is None:
        raise ExampleError(
            f"batch {batch:02d} has no sample yet: run `{_command('sample', batch)}`"
        )
    status, why = state["status"], (why or "").strip()
    if decision or why:
        if status != "stopped":
            raise ExampleError(
                f"a decision is only for a stopped batch; batch {batch:02d} is {status}"
            )
        if not (decision and why):
            raise ExampleError(
                '--decision and --why go together: say why, as in --why "..."'
            )
        return _decide(root, state, decision, why)
    if status == "sampled":
        return _judge(root, state, lengths)
    if status == "correcting":
        return _corrected(root, state, lengths)
    if status == "stopped":
        refuse_if_stopped(root)
    if status == "rewrite":
        _set_aside(root, state)
        raise ExampleError(
            f"batch {batch:02d} is being rewritten: finish it, then run "
            f'`{_command("sample", batch)} --fix "..."`'
        )
    raise ExampleError(f"batch {batch:02d} is already {status}")
