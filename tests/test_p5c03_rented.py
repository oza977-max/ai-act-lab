"""P5-C03: the rented exam's stops, retries, privacy and verdict (ADR-029)."""

import json
import subprocess

import pytest

from lab import rented
from lab.bakeoff import SMOKE_PROMPT, load_exam
from lab.prompt import fill
from tests.rented_app import (
    MODEL,
    answers_right,
    everything_written,
    failed,
    finished,
    gold_rows,
)

IDS = [r["id"] for r in gold_rows()]
BUSY = failed("API Error: Overloaded", 529)
REFUSED = failed("API Error: 400 not allowed", 400)
POLICY = failed("Claude is unable to respond to this request: Usage Policy")
LIMIT = failed("You've hit your limit \u00b7 resets 3pm", 429)
SIGNED_OUT = failed("Not logged in \u00b7 Please run /login")


@pytest.fixture
def waits(monkeypatch):
    seen = []
    monkeypatch.setattr(rented, "pause", seen.append)
    return seen


@pytest.fixture
def folder(tmp_path, monkeypatch, waits):
    monkeypatch.setattr(rented, "RESULTS_DIR", tmp_path)
    return tmp_path / MODEL


def go(command="run", *extra):
    return rented.main([command, "--model", MODEL, *extra])


def record(folder):
    return json.loads((folder / "run.json").read_text())


def rows(folder):
    return [
        json.loads(line)
        for line in (folder / "outputs.jsonl").read_text().split("\n")
        if line
    ]


def stop_after(n, failure):
    right = answers_right()
    return lambda prompt, count: right(prompt, count) if count <= n else failure


def refuse(*ids, failure=REFUSED):
    """Refuses these cases; the made-up case and all others are answered."""
    right = answers_right()
    texts = [r["description"].strip() for r in gold_rows() if r["id"] in ids]

    def reply(prompt, n):
        if any(text in prompt for text in texts):
            return failure
        if "fictional retailer" in prompt:
            return finished("{}")
        return right(prompt, n)

    return reply


# ---------- the request ----------


def test_every_case_starts_afresh_with_nothing_to_look_at(provider, folder):
    provider.reply = stop_after(2, REFUSED)
    go()
    command, first = provider.commands[0], provider.settings[0]
    after = {flag: command[command.index(flag) + 1] for flag in (
        "--model", "--effort", "--tools", "--setting-sources", "--output-format")}  # fmt: skip
    assert after == {
        "--model": MODEL,
        "--effort": "medium",
        "--tools": "",
        "--setting-sources": "",
        "--output-format": "json",
    }
    settings = json.loads(command[command.index("--settings") + 1])
    assert settings == {"switchModelsOnFlag": False}
    for flag in ("--no-session-persistence", "--strict-mcp-config", "--disable-slash-commands"):  # fmt: skip
        assert flag in command
    assert not {"--continue", "--resume", "--fallback-model"} & set(command)
    assert first["files"] == [] and not first["folder"].exists()
    assert first["folder"] != provider.settings[1]["folder"]
    assert rented.ROOT not in first["folder"].parents
    assert set(first["env"]) <= {"HOME", "USER", "PATH", "LANG"}


def test_every_case_is_sent_in_the_pinned_prompt_and_in_order(provider, folder):
    provider.reply = answers_right()
    assert go() == 0
    exam = load_exam()
    expected = [fill(exam.prompt_text, text) for _, text in exam.cases]
    assert provider.prompts == expected


# ---------- one try per case ----------


def test_a_busy_provider_is_asked_again_and_the_answer_counts_once(
    provider, folder, waits
):
    right = answers_right()
    provider.reply = lambda prompt, n: BUSY if n in (1, 2) else right(prompt, n)
    assert go() == 0
    assert waits == [5, 10]
    assert [r["id"] for r in rows(folder)] == IDS
    text = (folder / "summary.md").read_text()
    assert f"no answer: 2 ({IDS[0]}: http_529, http_529)" in text


def test_the_summary_says_when_every_request_was_answered(provider, folder):
    provider.reply = answers_right()
    assert go() == 0
    assert "brought no answer: 0." in (folder / "summary.md").read_text()


def test_a_request_cut_off_by_the_owner_is_listed(provider, folder):
    right = answers_right()
    provider.reply = lambda prompt, n: (
        KeyboardInterrupt() if n == 3 else right(prompt, n)
    )
    assert go() == 130
    assert go() == 0
    assert (
        f"no answer: 1 ({IDS[2]}: interrupted)" in (folder / "summary.md").read_text()
    )


def test_a_skip_cut_off_halfway_is_not_written_twice(provider, folder):
    provider.reply = refuse(IDS[2])
    go()
    with (folder / "outputs.jsonl").open("a") as sheet:
        sheet.write(json.dumps({"id": IDS[2], "error": "missing"}) + "\n")
    assert go("run", "--skip", IDS[2]) == 0
    assert [r["id"] for r in rows(folder)] == IDS


def test_a_path_on_this_computer_is_blanked(provider):
    home = "/" + "Users/someone/work"
    provider.reply = lambda prompt, n: finished(
        f'{{"reason": "{home}", "b": "/private/var/folders/ab/x"}}'
    )
    raw = rented.ask_once(MODEL, "hello").raw
    assert json.loads(raw) == {"reason": "[path removed]", "b": "[path removed]"}


@pytest.mark.parametrize(
    "words", ["read ECONNRESET", "fetch failed", "getaddrinfo ENOTFOUND", "terminated"]
)
def test_other_words_for_a_lost_connection(provider, words):
    provider.reply = lambda prompt, n: failed(f"API Error: {words}")
    with pytest.raises(rented.NoAnswer) as caught:
        rented.ask_once(MODEL, "hello")
    assert (caught.value.kind, caught.value.code) == ("busy", "no_connection")


def test_a_long_loss_of_connection_is_never_offered_as_a_case_to_skip(
    provider, folder, capsys
):
    lost = failed("API Error: Connection error.")
    right = answers_right()
    provider.reply = lambda prompt, n: (
        right(prompt, n) if n <= 2 else lost if n <= 9 else finished("{}")
    )
    assert go() == 1
    assert "--skip" not in capsys.readouterr().out
    assert record(folder)["stopped_at"]["kind"] == "busy"
    assert len(record(folder)["no_answer"]) == 7


@pytest.mark.parametrize("text", ["", "no idea", "{broken", '{"tier": "minimal"}'])
def test_a_bad_answer_is_kept_and_never_asked_again(provider, folder, text):
    right = answers_right()
    provider.reply = lambda prompt, n: finished(text) if n == 1 else right(prompt, n)
    assert go() == 0
    assert len(provider.prompts) == 100
    assert rows(folder)[0]["raw"] == text
    metrics = json.loads((folder / "metrics.json").read_text())["measures"]
    assert metrics["tier_accuracy"]["k"] == 99


def test_a_cut_off_answer_is_an_answer(provider, folder):
    right = answers_right()
    provider.reply = lambda prompt, n: (
        finished('{"tier": "hi', stop="max_tokens") if n == 1 else right(prompt, n)
    )
    assert go() == 0
    assert rows(folder)[0]["reply_status"] == "cut off"
    assert "Cut off at the length limit: 1" in (folder / "summary.md").read_text()


def test_a_provider_that_stays_busy_stops_the_run(provider, folder, waits, capsys):
    provider.reply = stop_after(3, BUSY)
    assert go() == 1
    assert len(waits) == 6 and len(provider.prompts) == 3 + 7
    assert record(folder)["status"] == "stopped"
    assert record(folder)["cases_answered"] == 3
    assert "later" in capsys.readouterr().out


def test_a_finished_run_cannot_be_run_again(provider, folder, capsys):
    provider.reply = answers_right()
    assert go() == 0
    before = everything_written(folder)
    assert go() == 1
    assert "taken once" in capsys.readouterr().err
    assert everything_written(folder) == before
    assert len(provider.prompts) == 100


def test_scoring_that_was_cut_off_is_done_again_without_asking(provider, folder):
    provider.reply = answers_right()
    assert go() == 0
    (folder / "summary.md").unlink()
    assert go() == 0
    assert (folder / "summary.md").exists() and len(provider.prompts) == 100


def test_answers_changed_or_reordered_by_hand_are_refused(provider, folder, capsys):
    provider.reply = stop_after(3, BUSY)
    go()
    kept = rows(folder)
    (folder / "outputs.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in (kept[1], kept[0], kept[2]))
    )
    assert go() == 1
    assert "changed" in capsys.readouterr().err


def test_a_run_under_other_conditions_does_not_go_on(
    provider, folder, monkeypatch, capsys
):
    provider.reply = stop_after(3, BUSY)
    go()
    monkeypatch.setattr(rented, "SYSTEM_PROMPT", "Other words.")
    assert go() == 1
    assert "command" in capsys.readouterr().err


@pytest.mark.parametrize("whole", [True, False])
def test_a_last_line_cut_off_by_a_crash(provider, folder, whole):
    """A whole answer that lost only its line end is kept; a part of one is asked again."""
    provider.reply = stop_after(3, BUSY)
    go()
    path = folder / "outputs.jsonl"
    path.write_bytes(path.read_bytes()[: -1 if whole else -20])
    provider.reply, before = answers_right(), len(provider.prompts)
    assert go() == 0
    assert len(provider.prompts) - before == (97 if whole else 98)
    assert [r["id"] for r in rows(folder)] == IDS


def test_stopping_by_hand_keeps_the_answers(provider, folder, monkeypatch):
    provider.reply = stop_after(2, BUSY)

    def ctrl_c(seconds):
        raise KeyboardInterrupt

    monkeypatch.setattr(rented, "pause", ctrl_c)
    assert go() == 130
    assert record(folder)["status"] == "stopped" and len(rows(folder)) == 2


def test_two_windows_cannot_run_at_once(provider, folder, capsys):
    right = answers_right()
    second = []

    def reply(prompt, n):
        if n == 1:
            second.append(go())
        return right(prompt, n)

    provider.reply = reply
    assert go() == 0
    assert second == [1]
    assert "another window" in capsys.readouterr().err


# ---------- refusals ----------


@pytest.mark.parametrize(
    "failure",
    [
        REFUSED,
        POLICY,
        finished("", stop="refusal"),
        finished("{}", model="claude-haiku-5-5"),
        failed("the response was longer than allowed"),
    ],
)
def test_only_a_refused_case_can_be_skipped(provider, folder, capsys, failure):
    provider.reply = refuse(IDS[2], failure=failure)
    assert go() == 1
    assert f"--skip {IDS[2]}" in capsys.readouterr().out
    assert go("run", "--skip", IDS[5]) == 1
    assert go("run", "--skip", IDS[2]) == 0
    assert rows(folder)[2]["error"] == "missing" and len(rows(folder)) == 100
    metrics = json.loads((folder / "metrics.json").read_text())["measures"]
    assert metrics["tier_accuracy"]["k"] == 99 and metrics["tier_accuracy"]["n"] == 100
    assert f"Never answered: {IDS[2]}" in (folder / "summary.md").read_text()


@pytest.mark.parametrize("failure", [BUSY, LIMIT, SIGNED_OUT])
def test_a_case_that_was_not_refused_cannot_be_skipped(
    provider, folder, failure, capsys
):
    provider.reply = stop_after(2, failure)
    go()
    assert "--skip" not in capsys.readouterr().out
    assert go("run", "--skip", IDS[2]) == 1
    assert len(rows(folder)) == 2


def test_refusals_in_a_row_and_of_the_first_case_do_not_block_the_run(provider, folder):
    provider.reply = refuse(IDS[0], IDS[1])
    assert go() == 1
    assert go("run", "--skip", IDS[0]) == 1
    assert go("run", "--skip", IDS[1]) == 0
    assert [r["id"] for r in rows(folder) if r.get("error")] == IDS[:2]


@pytest.mark.parametrize("answered", [0, 2])
def test_an_account_problem_is_never_offered_as_a_case_to_skip(
    provider, folder, capsys, answered
):
    """The made-up case is turned down too, so it is not about the exam case."""
    location = failed("API Error: 400 not in your location", 400)
    provider.reply = stop_after(answered, location)
    assert go() == 1
    out = capsys.readouterr().out
    assert "--skip" not in out and "location" in out
    assert go("run", "--skip", IDS[answered]) == 1
    assert len(rows(folder)) == answered


def test_a_refused_case_asked_again_leaves_a_trace(provider, folder):
    provider.reply = refuse(IDS[2])
    go()
    provider.reply = answers_right()
    assert go() == 0
    assert record(folder)["no_answer"] == [{"case": IDS[2], "code": "http_400"}]
    text = (folder / "summary.md").read_text()
    assert f"Requests that brought no answer: 1 ({IDS[2]}: http_400)" in text


@pytest.mark.parametrize("second", [LIMIT, BUSY, SIGNED_OUT, KeyboardInterrupt()])
def test_the_trace_is_kept_when_the_check_after_it_fails(provider, folder, second):
    right = answers_right()
    replies = {3: finished("", stop="refusal"), 4: second}
    provider.reply = lambda prompt, n: replies.get(n) or right(prompt, n)
    assert go() in (1, 130)
    assert record(folder)["status"] == "stopped"
    assert go() == 0
    assert record(folder)["no_answer"] == [{"case": IDS[2], "code": "refusal"}]
    assert f"no answer: 1 ({IDS[2]}: refusal)" in (folder / "summary.md").read_text()


def test_an_app_that_does_not_start_stops_at_once_and_says_why(
    provider, folder, waits, capsys
):
    provider.reply = lambda prompt, n: subprocess.CompletedProcess(
        [], 1, "", "error: unknown option"
    )
    assert go() == 1
    assert waits == [] and "unknown option" in capsys.readouterr().out
    assert "unknown option" not in everything_written(folder)


@pytest.mark.parametrize(
    "sign_in, words",
    [
        ({"loggedIn": False, "authMethod": "none"}, "claude auth login"),
        ({"loggedIn": True, "authMethod": "console"}, "subscription"),
        ({"loggedIn": True, "authMethod": "claude.ai", "apiKeySource": "x"}, "subscription"),
    ],
)  # fmt: skip
@pytest.mark.parametrize("command", ["try", "run"])
def test_only_a_subscription_sign_in_is_used(
    provider, folder, capsys, sign_in, words, command
):
    provider.sign_in = sign_in
    assert go(command) == 1
    assert words in capsys.readouterr().err and provider.prompts == []


def test_a_limit_met_while_checking_the_account_is_named(provider, folder, capsys):
    provider.reply = lambda prompt, n: REFUSED if n == 1 else LIMIT
    assert go() == 1
    out = capsys.readouterr().out
    assert "resets 3pm" in out and "claude auth login" not in out
    assert record(folder)["stopped_at"]["kind"] == "limit"


def test_a_run_with_no_answers_yet_is_not_tied_to_its_first_conditions(
    provider, folder, monkeypatch
):
    provider.reply = lambda prompt, n: failed("no such model", 404)
    assert go() == 1
    monkeypatch.setattr(rented, "SYSTEM_PROMPT", "Other words.")
    provider.reply = answers_right()
    assert go() == 0


def test_an_updated_app_is_recorded_and_does_not_block_the_run(provider, folder):
    provider.reply = stop_after(2, BUSY)
    go()
    provider.version, provider.reply = "2.1.400 (Claude Code)", answers_right()
    assert go() == 0
    assert record(folder)["app_versions"] == [
        "2.1.288 (Claude Code)",
        "2.1.400 (Claude Code)",
    ]


# ---------- what each failure means ----------


@pytest.mark.parametrize(
    "reply, kind",
    [
        (SIGNED_OUT, "stopped"),
        (failed("API Error: 401 token expired", 401), "stopped"),
        (failed("API Error: 403", 403), "stopped"),
        (LIMIT, "limit"),
        (failed("Claude usage limit reached. Your limit will reset at 3pm"), "limit"),
        (failed("API Error: 429 rate limited, try again", 429), "busy"),
        (BUSY, "busy"),
        (failed("API Error: Connection error."), "busy"),
        (failed("API Error: 500", 500), "busy"),
        (failed("no such model", 404), "stopped"),
        (REFUSED, "refused"),
        (POLICY, "refused"),
        (finished("hello", model="claude-haiku-5-5"), "refused"),
        (subprocess.TimeoutExpired("claude", 300), "busy"),
        ("", "busy"),
        ("not json", "busy"),
        ("[]", "busy"),
        ("null", "busy"),
        ('{"is_error": false}', "busy"),
        ({**finished("x"), "result": None}, "busy"),
        ({**finished("x"), "modelUsage": None}, "busy"),
    ],
)
def test_each_failure_is_read_as_what_it_is(provider, reply, kind):
    provider.reply = lambda prompt, n: reply
    with pytest.raises(rented.NoAnswer) as caught:
        rented.ask_once(MODEL, "hello")
    assert caught.value.kind == kind


def test_a_missing_app_is_said_plainly(provider, folder, capsys):
    provider.reply = lambda prompt, n: FileNotFoundError("claude")
    assert go("try") == 1
    assert "Claude Code app" in capsys.readouterr().err


def test_an_app_that_hangs_at_the_sign_in_check_is_said_plainly(
    monkeypatch, provider, folder, capsys
):
    def hang(command, **options):
        raise subprocess.TimeoutExpired(command, 300)

    monkeypatch.setattr(rented.subprocess, "run", hang)
    assert go() == 1
    assert "did not respond" in capsys.readouterr().err


def test_the_message_of_a_failure_is_shown_but_not_saved(provider, folder, capsys):
    provider.reply = lambda prompt, n: failed("organisation 998877 is off", 403)
    go()
    assert "998877" in capsys.readouterr().out
    assert "998877" not in everything_written(folder)


# ---------- odd but real replies ----------


def test_odd_line_breaks_and_a_missing_cost(provider, folder):
    odd = "first\u2028second\x85third\r\n\U0001f600"
    right = answers_right()
    provider.reply = lambda prompt, n: (
        finished(odd, usage=False) if n == 1 else right(prompt, n)
    )
    assert go() == 0
    assert rows(folder)[0]["raw"] == odd
    text = (folder / "summary.md").read_text()
    assert "without a reported cost, left out: 1" in text
    assert "$0.40" in text  # 99 answers at the $0.004 the app reports


def test_no_reported_cost_means_no_cost_is_claimed(provider, folder):
    provider.reply = lambda prompt, n: finished("no idea", usage=False)
    assert go() == 0
    text = (folder / "summary.md").read_text()
    assert "not known" in text and "$" not in text


# ---------- the rule ----------


@pytest.mark.parametrize(
    "right, answered, expected",
    [
        (90, 100, "met"),
        (68, 75, "met"),
        (89, 100, "close"),  # interval reaches 94%
        (67, 74, "close"),  # share 74%, interval reaches 82%
        (80, 100, "not met"),  # interval stops at 87%
        (60, 60, "not met"),  # share 60%, interval stops at 69%
        (40, 74, "not met"),  # one miss is close, the other is not
        (0, 0, "not met"),
    ],
)
def test_the_verdict_table(right, answered, expected):
    assert rented.verdict(right, answered, 100) == expected


def test_met_means_both_bars_for_every_possible_result():
    for answered in range(101):
        for right in range(answered + 1):
            met = answered >= 75 and right >= 0.9 * answered - 1e-9
            assert (rented.verdict(right, answered, 100) == "met") == met


# ---------- the trial ----------


def test_the_trial_sends_a_made_up_case_and_saves_nothing(provider, folder, capsys):
    provider.reply = lambda prompt, n: finished('{"tier": "minimal"}')
    assert go("try") == 0
    sent = provider.prompts[0]
    made_up = SMOKE_PROMPT.split("<<<CASE")[1].split("CASE>>>")[0]
    assert sent == fill(load_exam().prompt_text, made_up)
    assert not any(r["description"].strip() in sent for r in gold_rows())
    assert not folder.exists()
    out = capsys.readouterr().out
    assert "The sign-in works" in out and "100 cases take about" in out


def test_the_trial_says_when_the_sign_in_is_missing(provider, folder, capsys):
    provider.reply = lambda prompt, n: SIGNED_OUT
    assert go("try") == 1
    assert "claude auth login" in capsys.readouterr().out


def test_the_trial_shows_no_address_and_no_control_characters(provider, folder, capsys):
    provider.reply = lambda prompt, n: finished("for someone@example.invalid\x1b[2J")
    assert go("try") == 0
    out = capsys.readouterr().out
    assert "[address removed]" in out and "\x1b" not in out
