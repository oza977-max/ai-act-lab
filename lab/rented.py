"""Give the bake-off exam to a rented large model (specs-002 ADR-029, R2-ME-9).

Commands:
    python -m lab.rented try --model gemini-3.8-flash    one made-up case; saves nothing
    python -m lab.rented run --model gemini-3.8-flash    the 100 gold cases, then the score

The access key is typed at a hidden prompt. It is sent only to the provider, in a request
header, and is never saved or shown. A run that stops goes on with the same command: a
case that has an answer is never asked again.
"""

from __future__ import annotations

import argparse
import datetime
import fcntl
import getpass
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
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
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"
MAX_TOKENS = 16_384  # thinking included, so that thinking does not cut the answer off
TIMEOUT_SECONDS = 300
WAITS = (5, 10, 20, 40, 60, 60)  # between tries when no answer came back
LONGEST_WAIT = 120
CODE_PATTERN = re.compile(r"[a-z][a-z_]{0,39}")
KEY_PATTERN = re.compile(r"[\x21-\x7e]{8,}")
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
    # US dollars per million tokens (input, output with thinking), read 2026-12-28.
    price_2026: tuple[float, float]
    price_2027: tuple[float, float]


MODELS = {
    "gemini-3.8-flash": RentedModel(
        provider="Google",
        printed_name="Gemini 3.8 Flash",
        thinking="medium",
        price_2026=(0.75, 3.75),
        price_2027=(1.50, 7.50),
    )
}


# ---------- one request ----------


@dataclass(frozen=True)
class Answer:
    raw: str
    status: str
    seconds: float
    tokens: dict | None


class NoAnswer(Exception):
    """The provider sent no answer. `kind` is busy, daily, refused or stopped."""

    def __init__(
        self,
        kind: str,
        code: str,
        detail: str = "",
        wait: float = 0,
        again: bool = False,
    ):
        super().__init__(code)
        self.kind, self.code, self.detail, self.wait = kind, code, detail, wait
        self.again = again or kind == "busy"  # may pass, so worth another try


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the key to another address, so none is followed."""

    def redirect_request(self, *args, **kwargs):
        return None


def _error_fields(body: bytes) -> tuple[str, str, float, str]:
    """(short code, message, seconds to wait, whole text) from either error shape."""
    text = body.decode("utf-8", "replace")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return "", "", 0, text
    if isinstance(data, list) and data:
        data = data[0]
    error = data.get("error") if isinstance(data, dict) else None
    if not isinstance(error, dict):
        return "", "", 0, text
    code = error.get("code")
    if not isinstance(code, str):  # the other shape: a number here, the word in status
        code = str(error.get("status") or "").lower()
    delay = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', text)
    return (
        code if CODE_PATTERN.fullmatch(code) else "",
        str(error.get("message") or ""),
        float(delay.group(1)) if delay else 0,
        text,
    )


def _http_failure(status: int, body: bytes, key: str) -> NoAnswer:
    code, message, wait, text = _error_fields(body)
    detail = _printable(message.replace(key, "[key]"), 300)
    name = f"http_{status}" + (f" {code}" if code and key not in code else "")
    if status == 429 and (code == "quota_exceeded" or "perday" in text.lower()):
        return NoAnswer("daily", name, detail)
    if status == 429 or status >= 500:
        return NoAnswer("busy", name, detail, min(wait, LONGEST_WAIT))
    about_account = "api key" in message.lower() or code == "failed_precondition"
    if status == 400 and not about_account:
        return NoAnswer("refused", name, detail)
    return NoAnswer("stopped", name, detail)


def _tokens(usage) -> dict | None:
    names = {
        "input": "total_input_tokens",
        "output": "total_output_tokens",
        "thinking": "total_thought_tokens",
        "total": "total_tokens",
    }
    if not isinstance(usage, dict):
        return None
    counts = {k: usage.get(v, 0 if k == "thinking" else None) for k, v in names.items()}
    return counts if all(type(v) is int for v in counts.values()) else None


def _read_reply(body: bytes, seconds: float) -> Answer:
    try:
        reply = json.loads(body.decode("utf-8"))
        status = reply["status"]
        steps = reply.get("steps") or []
        raw = "".join(
            part["text"]
            for step in steps
            if step["type"] == "model_output"
            for part in step.get("content") or []
            if part["type"] == "text"
        )
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise NoAnswer("busy", "unreadable_reply") from exc
    if status not in ("completed", "incomplete"):
        code = status if CODE_PATTERN.fullmatch(str(status)) else "unknown"
        raise NoAnswer("refused", f"reply_{code}", again=True)
    return Answer(raw, status, round(seconds, 2), _tokens(reply.get("usage")))


def ask_once(model: str, prompt: str, key: str) -> Answer:
    """One request to the provider; NoAnswer when no answer came back."""
    body = {
        "model": model,
        "input": prompt,
        "store": False,
        "generation_config": {
            "thinking_level": MODELS[model].thinking,
            "max_output_tokens": MAX_TOKENS,
        },
    }
    request = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Api-Revision": API_REVISION,
            "x-goog-api-key": key,
        },
    )
    start = time.perf_counter()
    try:
        with urllib.request.build_opener(_NoRedirect).open(
            request, timeout=TIMEOUT_SECONDS
        ) as response:
            data = response.read()
    except urllib.error.HTTPError as exc:
        with exc:
            try:
                data = exc.read()
            except (OSError, http.client.HTTPException):
                data = b""
        raise _http_failure(exc.code, data, key) from None
    except (OSError, http.client.HTTPException) as exc:
        # The class name only: the text of a network error is never needed or saved.
        reason = getattr(exc, "reason", None)
        name = type(reason if isinstance(reason, Exception) else exc).__name__
        raise NoAnswer("busy", f"no_connection {name}") from None
    return _read_reply(data, time.perf_counter() - start)


def ask(model: str, prompt: str, key: str, echo: Callable[[str], None]) -> Answer:
    """Ask until one answer comes back. An answer of any quality ends it."""
    for wait in WAITS:
        try:
            return ask_once(model, prompt, key)
        except NoAnswer as exc:
            if not exc.again:
                raise
            seconds = max(wait, exc.wait)
            echo(f"  no answer yet ({exc.code}); trying again in {seconds:.0f} seconds")
            pause(seconds)
    return ask_once(model, prompt, key)


def made_up_prompt(exam: Exam) -> str:
    """The exam prompt with a harmless made-up case, which is not in the exam."""
    description = SMOKE_PROMPT.split("<<<CASE\n")[1].split("\nCASE>>>")[0]
    return fill(exam.prompt_text, description)


def _why_refused(
    refusal: NoAnswer, model: str, exam: Exam, key: str, echo: Callable
) -> NoAnswer:
    """Was it that case, or the account? The made-up case tells them apart."""
    echo("  a case was refused; checking the account with the made-up case")
    try:
        ask(model, made_up_prompt(exam), key, echo)
    except NoAnswer as exc:
        if exc.kind != "refused":
            return exc  # the daily limit, a busy line or the key: that is the reason
        refusal.kind = "stopped"
    return refusal


# ---------- the key ----------


def ask_key() -> str:
    if not sys.stdin.isatty():
        raise RentedError(
            "the key is typed by the owner in a terminal; run this command there"
        )
    return getpass.getpass("Paste your access key (nothing will show), then Enter: ")


def _checked_key(typed: str) -> str:
    key = typed.strip()
    if not KEY_PATTERN.fullmatch(key):
        raise RentedError(
            "that does not look like an access key (it is empty, short or has a space in "
            "it); nothing was sent"
        )
    return key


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
            "temperature": "ignored by the model",
            "thinking": entry.thinking,
            "max_tokens": MAX_TOKENS,
        },
        "api": f"{ENDPOINT} (revision {API_REVISION})",
    }


def _stop_advice(exc: NoAnswer, case_id: str) -> str:
    if exc.kind == "daily":
        return (
            "Today's free limit is used up. It resets at midnight Pacific time. Then run "
            "the same command again; it goes on from the next case."
        )
    if exc.kind == "busy":
        return "The provider is not answering. Run the same command again later."
    if exc.kind == "refused":
        return (
            f"The provider refused {case_id}. Run the same command again to ask it once "
            f"more, or add --skip {case_id} to count it as unanswered, which is marked wrong."
        )
    return (
        "The provider turned the request down, and not because of one case. Its message "
        "above says why. Check the key and the account (a new key can take a minute to "
        "work), then run the same command again."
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


def _stopped_at(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("stopped_at")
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
            "status": "running",
            "stopped_at": _stopped_at(path / "run.json"),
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


def run(
    model: str, skip: str | None, key_source: Callable[[], str], echo: Callable
) -> int:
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

        def add(row: dict) -> None:
            sheet.write(json.dumps(row, ensure_ascii=False) + "\n")
            sheet.flush()
            os.fsync(sheet.fileno())
            rows.append(row)

        if len(rows) < len(ids):
            key = _checked_key(key_source())
            if skip is not None:
                add({"id": skip, "error": "missing", "reason": stopped["code"]})
            save(status="running", stopped_at=None)
            echo(f"{len(ids)} cases; {len(rows)} already done.")
            try:
                for case_id, description in exam.cases[len(rows) :]:
                    prompt = fill(exam.prompt_text, description)
                    answer = ask(model, prompt, key, echo)
                    add(
                        {
                            "id": case_id,
                            "raw": answer.raw,
                            "seconds": answer.seconds,
                            "reply_status": answer.status,
                            "tokens": answer.tokens,
                        }
                    )
                    echo(f"  {len(rows)} of {len(ids)} cases answered")
            except NoAnswer as exc:
                case_id = ids[len(rows)]
                save(status="stopped", stopped_at=None)
                if exc.kind == "refused":
                    exc = _why_refused(exc, model, exam, key, echo)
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


def cost(rows: list[dict], price: tuple[float, float]) -> float:
    """US dollars at the paid list price. Thinking is billed as output."""
    counted = [r["tokens"] for r in rows if r.get("tokens")]
    sent = sum(t["input"] for t in counted)
    written = sum(t["total"] - t["input"] for t in counted)
    return (sent * price[0] + written * price[1]) / 1_000_000


def _cost_text(entry: RentedModel, rows: list[dict]) -> str:
    uncounted = sum("raw" in r and not r.get("tokens") for r in rows)
    if not any(r.get("tokens") for r in rows):
        return "The replies held no token counts, so the paid cost is not known."
    text = (
        f"At the paid list price it would cost ${cost(rows, entry.price_2026):.2f}, or "
        f"${cost(rows, entry.price_2027):.2f} from 1 January 2027 (prices read on "
        "2026-12-28)."
    )
    if uncounted:
        text += f" Answers without a token count, left out of the cost: {uncounted}."
    return text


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
    cut = sum(r.get("reply_status") == "incomplete" for r in rows)
    refused = [r["id"] for r in rows if r.get("error") == "missing"]
    seconds = [r["seconds"] for r in rows if "seconds" in r]
    average = f"{sum(seconds) / len(seconds):.1f}" if seconds else "no"
    total = len(rows)
    lines = [
        f"# {entry.printed_name} on the 100-case exam",
        "",
        (
            f"{entry.provider}'s `{record['model']}`, untrained, started "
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
            f"Valid records: {valid} of {total}. Cut off at the token limit: {cut}. Refused by "
            f"the provider: {', '.join(refused) or 'none'}."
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
        "## What was different from the small models' exam",
        "",
        (
            f"- It thinks before it answers, and this cannot be switched off (level: "
            f"{entry.thinking}). The small models ran with thinking off."
        ),
        (
            "- It ignores the temperature setting, so a repeat may give different answers. The "
            "small models ran at temperature 0."
        ),
        (
            f"- Its limit was {MAX_TOKENS:,} tokens, thinking included, against 400 for the "
            "small models."
        ),
        (
            f"- {entry.provider} hosts it and can change it. There is no fingerprint to "
            "record, only the name and the date."
        ),
        "",
        "## Cost and time",
        "",
        (
            "Meant for the free tier; the provider's replies do not say which tier was used. "
            + _cost_text(entry, rows)
        ),
        f"An answer took {average} seconds on average, waiting between tries not included.",
        (
            "On the free tier the provider may use what is sent to improve its products, and "
            "people may read it. That was acceptable only because every case is fictional and "
            "already public."
        ),
        "",
        "## What this cannot show",
        "",
        (
            "- One task, on public law, with 100 made-up cases. It is not evidence about a "
            "bank's own data or tasks."
        ),
        (
            "- The correct answers were drafted by another large model and partly judged by "
            "the owner."
        ),
        (
            "- The cases entered this public repository from 2026-11-07. The provider gives "
            "the model's latest update as September 2026 and states no knowledge cutoff. That "
            "the model had seen them is unlikely but cannot be ruled out."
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


def trial(model: str, key_source: Callable[[], str], echo: Callable) -> int:
    """One made-up case, which is not in the exam: does the key work, and how fast?"""
    exam = load_exam()
    key = _checked_key(key_source())
    try:
        answer = ask(model, made_up_prompt(exam), key, echo)
    except NoAnswer as exc:
        echo(f"No answer ({exc.code}). {exc.detail}".rstrip())
        echo(
            "The provider refused the made-up case. Nothing was saved."
            if exc.kind == "refused"
            else _stop_advice(exc, "the made-up case")
        )
        return 1
    readable = parse_answer(answer.raw)[1] == "ok"
    echo(f"The key works. One made-up case took {answer.seconds} seconds.")
    echo(f"Answer readable as a record: {'yes' if readable else 'no'}")
    if answer.tokens:
        echo(f"Tokens: {answer.tokens['input']} sent, {answer.tokens['output']} in the answer, "
             f"{answer.tokens['thinking']} thinking")  # fmt: skip
    echo(f"At this speed 100 cases take about {answer.seconds * 100 / 60:.0f} minutes.")
    echo("Answer:")
    echo(_printable(answer.raw.replace(key, "[key]"), 2000))
    return 0


def main(
    argv: list[str] | None = None,
    ask_key: Callable[[], str] = ask_key,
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
            return trial(args.model, ask_key, echo)
        return run(args.model, args.skip, ask_key, echo)
    except (RentedError, BakeoffError, OSError) as exc:
        print(f"rented: {exc}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        echo("Stopped.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
