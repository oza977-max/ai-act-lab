"""Plays the Claude Code app, for the P5-C03 tests: it answers instead of the real program."""

import json
import subprocess
from pathlib import Path

from lab.bakeoff import BAKEOFF_GOLD

MODEL = "claude-sonnet-5-6"


def gold_rows():
    return [
        json.loads(line)
        for line in BAKEOFF_GOLD.read_text(encoding="utf-8").split("\n")
        if line.strip()
    ]


def finished(text, stop="end_turn", usage=True, model=MODEL):
    """A reply with the fields a real one had on 2026-12-28."""
    return {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "api_error_status": None,
        "terminal_reason": "completed",
        "stop_reason": stop,
        "num_turns": 1,
        "session_id": "made-up-session",
        "result": text,
        "modelUsage": {model: {"outputTokens": 300}},
        **(
            {
                "total_cost_usd": 0.004,
                "usage": {
                    "input_tokens": 2,
                    "cache_read_input_tokens": 4900,
                    "cache_creation_input_tokens": 98,
                    "output_tokens": 300,
                    "output_tokens_details": {"thinking_tokens": 200},
                },
            }
            if usage
            else {}
        ),
    }


def failed(text, status=None, stop="stop_sequence"):
    return {
        **finished(text, stop=stop, usage=False),
        "is_error": True,
        "api_error_status": status,
        "terminal_reason": "api_error",
        "modelUsage": {},
    }


def answers_right(wrong=(), review=()):
    """Answers every case from the gold set, apart from the ids given."""
    rows = gold_rows()

    def reply(prompt, n):
        row = next(r for r in rows if r["description"].strip() in prompt)
        record = dict(row["gold"])
        if row["id"] in wrong:
            record.update(
                tier="minimal" if record["tier"] != "minimal" else "prohibited",
                route=None, annex_iii_area=None, annex_iii_point=None,
                annex_i_legislation=None, review_reason=None,
            )  # fmt: skip
        elif row["id"] in review:
            record.update(
                tier="needs-human-review", review_reason="missing-fact",
                route=None, annex_iii_area=None, annex_iii_point=None,
                annex_i_legislation=None,
            )  # fmt: skip
        return finished(json.dumps(record))

    return reply


def everything_written(folder):
    return "".join(
        p.read_text(encoding="utf-8") for p in folder.rglob("*") if p.is_file()
    )


class App:
    """`reply(prompt, n)` gives the n-th reply: a dict, raw text, or an exception to raise."""

    def __init__(self):
        self.reply = lambda prompt, n: finished("{}")
        self.version = "2.1.288 (Claude Code)"
        self.sign_in = {"loggedIn": True, "authMethod": "claude.ai", "email": "x"}
        self.prompts, self.commands, self.settings = [], [], []

    def run(self, command, **options):
        if "--version" in command:
            return subprocess.CompletedProcess(command, 0, self.version + "\n", "")
        if command[1:3] == ["auth", "status"]:
            return subprocess.CompletedProcess(command, 0, json.dumps(self.sign_in), "")
        folder = Path(options["cwd"])
        self.prompts.append(options["input"])
        self.commands.append(command)
        self.settings.append(
            {
                "env": options["env"],
                "folder": folder,
                "files": sorted(p.name for p in folder.iterdir()),
            }
        )
        reply = self.reply(options["input"], len(self.prompts))
        if isinstance(reply, BaseException):
            raise reply
        if isinstance(reply, subprocess.CompletedProcess):
            return reply
        text = reply if isinstance(reply, str) else json.dumps(reply)
        return subprocess.CompletedProcess(command, 0, text, "a warning")
