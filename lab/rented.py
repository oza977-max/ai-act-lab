"""Give the bake-off exam to a rented large model (specs-002 ADR-029, R2-ME-9).

Commands:
    python -m lab.rented try --model claude-sonnet-5-6    one made-up case; saves nothing
    python -m lab.rented run --model claude-sonnet-5-6    the 100 gold cases, then the score

Each case is a new conversation in the Claude Code app, signed in once by the owner with
`claude auth login`. No access key is used, and no account detail is saved. A run that stops
goes on with the same command: a case that has an answer is never asked again.
"""

from __future__ import annotations

import argparse
import datetime
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from lab import evaluate
from lab.bakeoff import (
    BAKEOFF_GOLD,
    ROOT,
    SMOKE_PROMPT,
    BakeoffError,
    Exam,
    _printable,
    _read_rows,
    _shown,
    _write_json,
    load_exam,
)
from lab.prompt import fill
from lab.records import parse_answer
from lab.stats import wilson

RESULTS_DIR = ROOT / "results" / "rented"
SYSTEM_PROMPT = (
    "You are a helpful assistant."  # in place of the app's coding instructions
)
TIMEOUT_SECONDS = 300
WAITS = (5, 10, 20, 40, 60, 60)  # between tries when no answer came back
KEPT_SETTINGS = ("HOME", "USER", "PATH", "LANG")  # so no access key set here is used
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PATH_PATTERN = re.compile(r"/(?:Users|home|private|var/folders)/[^\s\"']+")
ACCURACY_BAR = 90  # goal G-1's bars, in percent (ADR-029: fixed before any score)
SHARE_BAR = 75

pause = time.sleep


class RentedError(Exception):
    """The exam cannot run as asked; the message says why."""


@dataclass(frozen=True)
class RentedModel:
    provider: str
    printed_name: str
    thinking: str
    training_data_until: str  # from the provider's page, read 2026-12-28


MODELS = {
    "claude-sonnet-5-6": RentedModel(
        provider="Anthropic",
        printed_name="Claude Sonnet 5.6",
        thinking="medium",
        training_data_until="October 2026",
    )
}


# ---------- one request ----------


@dataclass(frozen=True)
class Answer:
    raw: str
    status: str
    seconds: float
    tokens: dict | None
    list_cost: float | None  # US dollars, as the app reports it


class NoAnswer(Exception):
    """No answer came back. `kind` is busy, limit, refused or stopped."""

    def __init__(self, kind: str, code: str, detail: str = ""):
        super().__init__(code)
        self.kind, self.code, self.detail = kind, code, _printable(detail, 300)


def _command(model: str) -> list[str]:
    """A new conversation with no tools, memory, project files or saved settings."""
    return [
        "claude",
        "-p",
        *("--model", model),
        *("--effort", MODELS[model].thinking),
        *("--system-prompt", SYSTEM_PROMPT),
        *("--tools", ""),
        *("--setting-sources", ""),
        # The app may otherwise hand a declined case to another model.
        *("--settings", json.dumps({"switchModelsOnFlag": False})),
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--no-session-persistence",
        *("--output-format", "json"),
    ]


def _run_app(command: list[str], prompt: str = "") -> str:
    """What the app prints, when started in a new empty folder."""
    settings = {k: os.environ[k] for k in KEPT_SETTINGS if k in os.environ}
    with tempfile.TemporaryDirectory(prefix="exam-") as empty:
        try:
            done = subprocess.run(
                command,
                input=prompt,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=TIMEOUT_SECONDS,
                cwd=empty,
                env=settings,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise NoAnswer("busy", "timeout") from exc
        except FileNotFoundError as exc:
            raise RentedError(
                "the Claude Code app is not installed (command `claude` not found)"
            ) from exc
    if done.returncode and not done.stdout.strip():
        raise NoAnswer("stopped", "app_did_not_start", done.stderr)
    return done.stdout


def _failure(text: str, status: int | None) -> NoAnswer:
    """What went wrong. Only the short code is ever saved; the text is shown on screen."""
    words = text.lower()
    code = f"http_{status}" if status else "app_error"
    if status in (401, 403) or "/login" in words or "not logged in" in words:
        return NoAnswer("stopped", f"{code} sign_in", text)
    if "limit" in words and "reset" in words:
        return NoAnswer("limit", f"{code} usage_limit", text)
    if "usage policy" in words:
        return NoAnswer("refused", f"{code} usage_policy", text)
    if status is None and re.search(
        r"connect|network|timed? ?out|socket|econn|enotfound|eai_again|fetch failed|terminated",
        words,
    ):
        return NoAnswer("busy", "no_connection", text)
    if status is None or status in (408, 429) or status >= 500:
        return NoAnswer("busy", code, text)
    return NoAnswer("stopped" if status == 404 else "refused", code, text)


def _tokens(usage) -> dict | None:
    try:
        counts = {
            "input": usage["input_tokens"]
            + usage["cache_read_input_tokens"]
            + usage["cache_creation_input_tokens"],
            "output": usage["output_tokens"],  # thinking included
            "thinking": usage["output_tokens_details"]["thinking_tokens"],
        }
    except (KeyError, TypeError):
        return None
    return counts if all(type(v) is int for v in counts.values()) else None


def ask_once(model: str, prompt: str) -> Answer:
    """One case in one new conversation; NoAnswer when no answer came back."""
    start = time.perf_counter()
    printed = _run_app(_command(model), prompt)
    seconds = round(time.perf_counter() - start, 2)
    try:
        reply = json.loads(printed)
        text, status = reply["result"], reply.get("api_error_status")
        failed, stop = reply["is_error"], reply.get("stop_reason")
        used = set(reply["modelUsage"])
        if not isinstance(text, str):
            raise TypeError("no text")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise NoAnswer("busy", "unreadable_reply") from exc
    if stop == "refusal":
        raise NoAnswer("refused", "refusal", text)
    if failed:
        raise _failure(text, status if type(status) is int else None)
    if used != {model}:
        raise NoAnswer("refused", "other_model", "Another model answered.")
    cost = reply.get("total_cost_usd")
    return Answer(
        raw=PATH_PATTERN.sub(
            "[path removed]", EMAIL_PATTERN.sub("[address removed]", text)
        ),
        status="cut off" if stop == "max_tokens" else "completed",
        seconds=seconds,
        tokens=_tokens(reply.get("usage")),
        list_cost=cost if type(cost) in (int, float) else None,
    )


def check_sign_in() -> None:
    """Only a subscription is used, so that no case is billed to another account."""
    try:
        status = json.loads(_run_app(["claude", "auth", "status"]))
        signed_in, method = status["loggedIn"], status["authMethod"]
    except (ValueError, KeyError, TypeError) as exc:
        raise RentedError(
            "the Claude Code app does not say if it is signed in"
        ) from exc
    if not signed_in:
        raise RentedError("not signed in; run `claude auth login`, then this again")
    if method != "claude.ai" or status.get("apiKeySource"):
        raise RentedError(
            "the app is not signed in with a Claude subscription; run `claude auth login` "
            "and choose the subscription"
        )


def ask(
    model: str,
    prompt: str,
    echo: Callable[[str], None],
    note: Callable[[NoAnswer], None] = lambda exc: None,
) -> Answer:
    """Ask until one answer comes back. An answer of any quality ends it.

    `note` is told of every request that brought no answer.
    """

    def once() -> Answer:
        try:
            return ask_once(model, prompt)
        except NoAnswer as exc:
            note(exc)
            raise
        except KeyboardInterrupt:
            note(NoAnswer("stopped", "interrupted"))
            raise

    for seconds in WAITS:
        try:
            return once()
        except NoAnswer as exc:
            if exc.kind != "busy":
                raise
            echo(f"  no answer yet ({exc.code}); trying again in {seconds} seconds")
            pause(seconds)
    return once()


def made_up_prompt(exam: Exam) -> str:
    """The exam prompt with a harmless made-up case, which is not in the exam."""
    description = SMOKE_PROMPT.split("<<<CASE\n")[1].split("\nCASE>>>")[0]
    return fill(exam.prompt_text, description)


def _why_refused(refusal: NoAnswer, model: str, exam: Exam, echo: Callable) -> NoAnswer:
    """Was it that case, or the account? The made-up case tells them apart."""
    echo("  checking the account with the made-up case")
    try:
        ask_once(model, made_up_prompt(exam))
    except NoAnswer as exc:
        if exc.kind != "refused":
            return exc  # a usage limit, a busy line or the sign-in: that is the reason
        refusal.kind = "stopped"
    else:
        refusal.kind = "refused"
    return refusal


# ---------- the run ----------


def _conditions(model: str, exam: Exam) -> dict:
    """What must be the same for a stopped run to go on."""
    entry = MODELS[model]
    return {
        "model": model,
        "provider": entry.provider,
        "prompt_file": exam.prompt_file,
        "prompt_version": exam.prompt_version,
        "prompt_sha256": exam.prompt_sha256,
        "guideline_version": exam.guideline_version,
        "gold_file": exam.gold_file,
        "gold_version": exam.gold_version,
        "gold_sha256": exam.gold_sha256,
        "settings": {
            "temperature": "not offered by the app",
            "thinking": entry.thinking,
            "max_tokens": "app-set",
        },
        "command": _command(model),
    }


def _stop_advice(exc: NoAnswer, case_id: str) -> str:
    if exc.kind == "limit":
        return (
            "Your plan's usage limit is reached; the message above says when it resets. Then "
            "run the same command again; it goes on from the next case."
        )
    if exc.kind == "busy":
        return "The provider is not answering. Run the same command again later."
    if exc.kind == "refused":
        return (
            f"No answer to {case_id}, while the made-up case was answered. Run the same command again to ask it once "
            f"more, or add --skip {case_id} to count it as unanswered, which is marked wrong."
        )
    return (
        "The request was turned down, and not because of one case. If the message above is "
        "about signing in, run `claude auth login`. Then run the same command again."
    )


def _mend(path: Path) -> None:
    """Repair a last line cut off by a crash: a whole answer is kept, a part is dropped."""
    data = path.read_bytes()
    if not data or data.endswith(b"\n"):
        return
    start = data.rfind(b"\n") + 1
    try:
        json.loads(data[start:].decode("utf-8"))
    except ValueError:
        os.truncate(path, start)
    else:
        with path.open("ab") as f:
            f.write(b"\n")


def _saved(path: Path, name: str):
    try:
        return json.loads(path.read_text(encoding="utf-8")).get(name)
    except (OSError, ValueError, AttributeError):
        return None


def _load_state(path: Path, conditions: dict, ids: list[str]) -> tuple[dict, list]:
    """The saved run and its answers, or a new record; refuses a run that does not match."""
    rows = _read_rows(path / "outputs.jsonl")
    if not rows:  # nothing answered yet, so an earlier stop binds nothing
        return {
            **conditions,
            "build_revision": "not given by the provider",
            "adapter_sha256": None,
            "run_date": datetime.date.today().isoformat(),
            "cases_planned": len(ids),
            "cases_answered": 0,
            "sign_in": "subscription",
            "app_versions": [],
            "no_answer": _saved(path / "run.json", "no_answer") or [],
            "status": "running",
            "stopped_at": _saved(path / "run.json", "stopped_at"),
        }, rows
    if not (path / "run.json").exists():
        raise RentedError(f"{_shown(path)} has answers but no run.json; look at it")
    try:
        record = json.loads((path / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RentedError(f"{_shown(path)}/run.json cannot be read") from exc
    if not isinstance(record, dict):
        raise RentedError(f"{_shown(path)}/run.json cannot be read")
    if record.get("status") == "complete" and (path / "summary.md").exists():
        raise RentedError(
            f"{_shown(path)} holds a finished run. The exam is taken once, so it cannot "
            "be run again"
        )
    changed = [k for k, v in conditions.items() if record.get(k) != v]
    if changed:
        raise RentedError(
            f"the stopped run was made under other conditions ({', '.join(changed)}); it "
            "cannot go on"
        )
    if [row.get("id") for row in rows] != ids[: len(rows)]:
        raise RentedError(
            f"{_shown(path)}/outputs.jsonl does not hold the first {len(rows)} cases in "
            "order; it was changed"
        )
    return record, rows


def run(model: str, skip: str | None, echo: Callable) -> int:
    exam = load_exam()
    out = RESULTS_DIR / model
    ids = [case_id for case_id, _ in exam.cases]
    out.mkdir(parents=True, exist_ok=True)
    with (out / "outputs.jsonl").open("a", encoding="utf-8") as sheet:
        try:
            fcntl.flock(sheet, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RentedError("this run is already going in another window") from exc
        _mend(out / "outputs.jsonl")
        record, rows = _load_state(out, _conditions(model, exam), ids)
        stopped = record.get("stopped_at") or {}
        if skip is not None and (
            stopped.get("kind") != "refused" or stopped.get("case") != skip
        ):
            raise RentedError(
                "--skip is only for the case the provider has just refused; no other case "
                "can be left out"
            )

        def save(**changes) -> None:
            record.update(changes, cases_answered=len(rows))
            _write_json(out / "run.json", record)

        def note(exc: NoAnswer) -> None:
            record["no_answer"].append({"case": ids[len(rows)], "code": exc.code})
            save()

        def add(row: dict) -> None:
            sheet.write(json.dumps(row, ensure_ascii=False) + "\n")
            sheet.flush()
            os.fsync(sheet.fileno())
            rows.append(row)

        if len(rows) < len(ids):
            check_sign_in()
            version = _printable(_run_app(["claude", "--version"]).strip(), 60)
            if version not in record["app_versions"]:
                record["app_versions"].append(version)
            if skip is not None and ids[len(rows)] == skip:
                add({"id": skip, "error": "missing", "reason": stopped["code"]})
            save(status="running", stopped_at=None)
            echo(f"{len(ids)} cases; {len(rows)} already done.")
            try:
                for case_id, description in exam.cases[len(rows) :]:
                    prompt = fill(exam.prompt_text, description)
                    answer = ask(model, prompt, echo, note)
                    add(
                        {
                            "id": case_id,
                            "raw": answer.raw,
                            "seconds": answer.seconds,
                            "reply_status": answer.status,
                            "tokens": answer.tokens,
                            "list_cost": answer.list_cost,
                        }
                    )
                    echo(f"  {len(rows)} of {len(ids)} cases answered")
            except NoAnswer as exc:
                case_id = ids[len(rows)]
                save(status="stopped", stopped_at=None)
                # An error without a number may be about the case or the connection.
                if exc.kind == "refused" or exc.code == "app_error":
                    exc = _why_refused(exc, model, exam, echo)
                save(stopped_at={"case": case_id, "kind": exc.kind, "code": exc.code})
                echo(f"Stopped at {case_id} ({exc.code}). {exc.detail}".rstrip())
                echo(_stop_advice(exc, case_id))
                return 1
            except BaseException as exc:
                save(status="stopped", stopped_at=None)
                if not isinstance(exc, KeyboardInterrupt):
                    raise
                echo(
                    "Stopped. The answers are kept; the same command goes on from here."
                )
                return 130
        if (
            record["status"] != "complete"
        ):  # else: finished, but the scoring was cut off
            save(
                status="complete",
                stopped_at=None,
                finished_on=datetime.date.today().isoformat(),
            )
    return score(out, record, rows, echo)


# ---------- the score ----------


def verdict(right: int, answered: int, total: int) -> str:
    """ADR-029's rule, fixed before any score: met, close or not met."""
    missed = []
    if not answered or 100 * right < ACCURACY_BAR * answered:
        missed.append((right, answered, ACCURACY_BAR))
    if 100 * answered < SHARE_BAR * total:
        missed.append((answered, total, SHARE_BAR))
    if not missed:
        return "met"
    for k, n, bar in missed:
        interval = wilson(k, n)
        if interval is None or 100 * interval[1] < bar:
            return "not met"
    return "close"


VERDICT_TEXT = {
    "met": "**Met.** Both bars are reached. Renting this model was enough on this exam.",
    "close": (
        "**Close.** A bar is missed, but by less than this exam can measure. It cannot "
        "settle whether renting is enough."
    ),
    "not met": (
        "**Not met.** This model with this prompt did not reach the bars. It does not show "
        "that a stronger model would fail."
    ),
}


def _cost_text(rows: list[dict]) -> str:
    costs = [r["list_cost"] for r in rows if r.get("list_cost") is not None]
    if not costs:
        return "The app reported no cost, so the list-price cost is not known."
    text = (
        f"It ran on the owner's Claude subscription. The app puts the same "
        f"tokens at ${sum(costs):.2f} at list price, with its discount for repeated text."
    )
    if uncounted := sum("raw" in r and r.get("list_cost") is None for r in rows):
        text += f" Answers without a reported cost, left out: {uncounted}."
    return text


def by_decider(rows: list[dict]) -> dict[str, evaluate.Measures]:
    """The scorer's own measures, for the owner's answers and for Claude's."""
    gold = evaluate.load_gold(BAKEOFF_GOLD)
    decided = {r["id"]: r["decided_by"] for r in _read_rows(BAKEOFF_GOLD)}
    outputs = {r["id"]: r for r in rows}
    return {
        who: evaluate.evaluate(
            {i: record for i, record in gold.items() if decided[i] == who},
            {i: row for i, row in outputs.items() if decided[i] == who},
        )
        for who in ("owner", "claude")
    }


def _split_line(label: str, m: evaluate.Measures) -> str:
    interval = wilson(m.answered_correct, m.answered)
    shown = (
        f"{100 * interval[0]:.0f}% to {100 * interval[1]:.0f}%"
        if interval
        else "not defined"
    )
    return (
        f"| {label} ({m.total}) | {m.tier_correct} of {m.total} | "
        f"{m.answered_correct} of {m.answered} | {shown} |"
    )


def summary(record: dict, rows: list[dict], measures: dict) -> str:
    entry = MODELS[record["model"]]

    def line(label: str, key: str, bar: str) -> str:
        m = measures[key]
        shown = (
            f"{m['k']} of {m['n']} | {100 * m['low']:.0f}% to {100 * m['high']:.0f}%"
            if m["n"]
            else "none answered | not defined"
        )
        return f"| {label} | {shown} | {bar} |"

    answered = measures["share_answered"]["k"]
    result = verdict(
        measures["answered_case_accuracy"]["k"],
        answered,
        measures["share_answered"]["n"],
    )
    valid = sum(parse_answer(r.get("raw"))[1] == "ok" for r in rows if "raw" in r)
    cut = sum(r.get("reply_status") == "cut off" for r in rows)
    refused = [r["id"] for r in rows if r.get("error") == "missing"]
    failures: dict[str, list[str]] = {}
    for item in record["no_answer"]:
        failures.setdefault(item["case"], []).append(item["code"])
    listed = "; ".join(f"{case}: {', '.join(c)}" for case, c in failures.items())
    seconds = [r["seconds"] for r in rows if "seconds" in r]
    average = f"{sum(seconds) / len(seconds):.1f}" if seconds else "no"
    total = len(rows)
    split = by_decider(rows)
    lines = [
        f"# {entry.printed_name} on the 100-case exam",
        "",
        (
            f"The large model: {entry.provider}'s `{record['model']}`, untrained by us, started "
            f"{record['run_date']} and finished {record['finished_on']}. Prompt "
            f"{record['prompt_version']}, gold set {record['gold_version']}, the same as the "
            "bake-off."
        ),
        "",
        "| Measure | Result | 95% interval | Bar |",
        "|---|---|---|---|",
        line("Tier correct", "tier_accuracy", "none"),
        line("Cases answered", "share_answered", f"at least {SHARE_BAR}%"),
        line(
            "Right when it answered",
            "answered_case_accuracy",
            f"at least {ACCURACY_BAR}%",
        ),
        "",
        (
            f"Valid records: {valid} of {total}. Cut off at the length limit: {cut}. Never "
            f"answered: {', '.join(refused) or 'none'}. Requests that "
            f"brought no answer: {len(record['no_answer'])}{f' ({listed})' if listed else ''}."
        ),
        "",
        "## Verdict",
        "",
        VERDICT_TEXT[result],
        "",
        (
            "The rule was fixed before any score (specs-002/training-and-measurement.md, "
            "ADR-029)."
        ),
        "",
        "## Claude also wrote this exam",
        "",
        (
            f"Claude drafted the cases and answers and decided {split['claude'].total} of the "
            f"{total} answers; the owner decided {split['owner'].total}. Sonnet is a Claude "
            "model, so it may agree with those answers more easily than another model would. "
            "Every case was a new conversation with no memory, tools or files. That stops it "
            "looking anything up, but not a shared way of judging."
        ),
        "",
        "| Answers | Tier correct | Right when it answered | 95% interval |",
        "|---|---|---|---|",
        _split_line("Decided by the owner", split["owner"]),
        _split_line("Decided by Claude", split["claude"]),
        "",
        (
            "A gap between the two rows is a warning, not a measure of the bias: the groups "
            "differ in difficulty. The verdict uses all the cases."
        ),
        "",
        "## What was different from the small models' exam",
        "",
        (
            f"- It thinks before it answers (level asked for: {entry.thinking}). The small "
            "models ran with thinking off."
        ),
        (
            "- The app offers no temperature setting, so a repeat may give different answers. "
            "The small models ran at temperature 0."
        ),
        (
            "- The app sets its own length limit, far above the 400 tokens of the small models."
        ),
        (
            "- The app adds its own short text to each request: its instructions, and details "
            "of the account and computer. The small models saw the exam prompt only."
        ),
        (
            f"- {entry.provider} hosts it and can change it. There is no fingerprint to "
            "record, only the name, the app's version and the date."
        ),
        "",
        "## Cost and time",
        "",
        _cost_text(rows),
        f"An answer took {average} seconds on average, waiting between tries not included.",
        (
            "The cases left this computer. That was acceptable only because every case is "
            "fictional and already public."
        ),
        "",
        "## What this cannot show",
        "",
        (
            "- One task, on public law, with 100 made-up cases. It is not evidence about a "
            "bank's own data or tasks."
        ),
        (
            "- The cases entered this public repository from 2026-11-07. The provider gives "
            f"{entry.training_data_until} as the end of the model's training data, so it "
            "should not have seen them."
        ),
    ]
    return "\n".join(lines) + "\n"


def score(out: Path, record: dict, rows: list[dict], echo: Callable) -> int:
    """Mark the answers with the slice 1 scorer, then write the summary."""
    if evaluate.main(["--gold", str(BAKEOFF_GOLD), "--run", str(out)]):
        return 1
    measures = json.loads((out / "metrics.json").read_text(encoding="utf-8"))[
        "measures"
    ]
    # In one step, because this file's presence means the run is finished.
    partial = out / "summary.partial"
    partial.write_text(summary(record, rows, measures), encoding="utf-8")
    os.replace(partial, out / "summary.md")
    echo(f"Summary written to {_shown(out / 'summary.md')}")
    return 0


# ---------- the trial ----------


def trial(model: str, echo: Callable) -> int:
    """One made-up case, which is not in the exam: does the sign-in work, and how fast?"""
    exam = load_exam()
    check_sign_in()
    try:
        answer = ask(model, made_up_prompt(exam), echo)
    except NoAnswer as exc:
        echo(f"No answer ({exc.code}). {exc.detail}".rstrip())
        echo(
            "The provider refused the made-up case. Nothing was saved."
            if exc.kind == "refused"
            else _stop_advice(exc, "the made-up case")
        )
        return 1
    readable = parse_answer(answer.raw)[1] == "ok"
    echo(f"The sign-in works. One made-up case took {answer.seconds} seconds.")
    echo(f"Answer readable as a record: {'yes' if readable else 'no'}")
    if answer.tokens:
        echo(
            f"Tokens: {answer.tokens['input']} sent, {answer.tokens['output']} written, of "
            f"which {answer.tokens['thinking']} thinking"
        )
    echo(f"At this speed 100 cases take about {answer.seconds * 100 / 60:.0f} minutes.")
    echo("Answer:")
    echo(_printable(answer.raw, 2000))
    return 0


def main(
    argv: list[str] | None = None,
    echo: Callable[[str], None] = print,
) -> int:
    parser = argparse.ArgumentParser(
        description="Give the bake-off exam to a rented large model."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("try", "send one made-up case; saves nothing"),
        ("run", "the 100 gold cases, then the score; goes on if it was stopped"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("--model", required=True, choices=sorted(MODELS))
        if name == "run":
            command.add_argument(
                "--skip",
                metavar="CASE",
                help="count the case the provider has just refused as unanswered",
            )
    args = parser.parse_args(argv)
    try:
        if args.command == "try":
            return trial(args.model, echo)
        return run(args.model, args.skip, echo)
    except (RentedError, BakeoffError, OSError) as exc:
        print(f"rented: {exc}", file=sys.stderr)
        return 1
    except NoAnswer:  # outside the cases: the sign-in check or the version
        print(
            "rented: the Claude Code app did not start or did not respond",
            file=sys.stderr,
        )
        return 1
    except KeyboardInterrupt:
        echo("Stopped.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
