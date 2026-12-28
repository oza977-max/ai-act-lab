"""P5-C03: the rented exam's stops, retries, key and verdict (ADR-029)."""

import io
import json

import pytest

from lab import rented
from lab.bakeoff import SMOKE_PROMPT, load_exam
from lab.prompt import fill
from tests.rented_server import (
    KEY,
    Provider,
    answers_right,
    everything_written,
    finished,
    gold_rows,
)

IDS = [r["id"] for r in gold_rows()]
BUSY = (503, {"error": {"code": "service_unavailable", "message": "busy"}})
REFUSED = (400, {"error": {"code": "invalid_request", "message": "not allowed"}})


@pytest.fixture
def waits(monkeypatch):
    seen = []
    monkeypatch.setattr(rented, "pause", seen.append)
    return seen


@pytest.fixture
def folder(tmp_path, monkeypatch, waits):
    monkeypatch.setattr(rented, "RESULTS_DIR", tmp_path)
    return tmp_path / "gemini-3.8-flash"


def go(command="run", *extra, key=KEY):
    return rented.main(
        [command, "--model", "gemini-3.8-flash", *extra], ask_key=lambda: key
    )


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
    return lambda body, count: right(body, count) if count <= n else failure


def refuse(*ids, failure=REFUSED):
    """Refuses these cases; the made-up case and all others are answered."""
    right = answers_right()
    texts = [r["description"].strip() for r in gold_rows() if r["id"] in ids]

    def reply(body, n):
        if any(text in body["input"] for text in texts):
            return failure
        if "fictional retailer" in body["input"]:
            return finished("{}")
        return right(body, n)

    return reply


# ---------- the request ----------


def test_the_request_asks_for_no_storage_and_the_stated_settings(provider, folder):
    provider.reply = stop_after(1, REFUSED)
    go()
    body = provider.requests[0]
    assert body["store"] is False
    assert body["generation_config"] == {
        "thinking_level": "medium",
        "max_output_tokens": 16_384,
    }
    assert gold_rows()[0]["description"].strip() in body["input"]
    assert set(body) == {"model", "input", "store", "generation_config"}


def test_a_redirect_is_not_followed_so_the_key_goes_nowhere_else(provider, folder):
    elsewhere = Provider()
    try:
        provider.redirect = elsewhere.url
        provider.reply = lambda body, n: (302, {})
        assert go() == 1
        assert elsewhere.paths == []
    finally:
        elsewhere.close()


def test_every_case_is_sent_in_the_pinned_prompt_and_in_order(provider, folder):
    provider.reply = answers_right()
    assert go() == 0
    exam = load_exam()
    expected = [fill(exam.prompt_text, text) for _, text in exam.cases]
    assert [r["input"] for r in provider.requests] == expected


# ---------- one try per case ----------


def test_a_busy_provider_is_asked_again_and_the_answer_counts_once(
    provider, folder, waits
):
    right = answers_right()
    provider.reply = lambda body, n: BUSY if n in (1, 2) else right(body, n)
    assert go() == 0
    assert waits == [5, 10]
    assert [r["id"] for r in rows(folder)] == IDS


@pytest.mark.parametrize("text", ["", "no idea", "{broken", '{"tier": "minimal"}'])
def test_a_bad_answer_is_kept_and_never_asked_again(provider, folder, text):
    right = answers_right()
    provider.reply = lambda body, n: finished(text) if n == 1 else right(body, n)
    assert go() == 0
    assert len(provider.requests) == 100
    assert rows(folder)[0]["raw"] == text
    metrics = json.loads((folder / "metrics.json").read_text())["measures"]
    assert metrics["tier_accuracy"]["k"] == 99


def test_a_cut_off_answer_is_an_answer(provider, folder):
    right = answers_right()
    provider.reply = lambda body, n: (
        finished('{"tier": "hi', status="incomplete") if n == 1 else right(body, n)
    )
    assert go() == 0
    assert rows(folder)[0]["reply_status"] == "incomplete"
    assert "Cut off at the token limit: 1" in (folder / "summary.md").read_text()


def test_a_provider_that_stays_busy_stops_the_run(provider, folder, waits, capsys):
    provider.reply = stop_after(3, BUSY)
    assert go() == 1
    assert len(waits) == 6 and len(provider.requests) == 3 + 7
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
    assert len(provider.requests) == 100


def test_scoring_that_was_cut_off_is_done_again_without_the_key(provider, folder):
    provider.reply = answers_right()
    assert go() == 0
    (folder / "summary.md").unlink()
    assert go(key="") == 0
    assert (folder / "summary.md").exists() and len(provider.requests) == 100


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
    monkeypatch.setattr(rented, "MAX_TOKENS", 9)
    assert go() == 1
    assert "settings" in capsys.readouterr().err


@pytest.mark.parametrize("whole", [True, False])
def test_a_last_line_cut_off_by_a_crash(provider, folder, whole):
    """A whole answer that lost only its line end is kept; a part of one is asked again."""
    provider.reply = stop_after(3, BUSY)
    go()
    path = folder / "outputs.jsonl"
    path.write_bytes(path.read_bytes()[: -1 if whole else -20])
    provider.reply, before = answers_right(), len(provider.requests)
    assert go() == 0
    assert len(provider.requests) - before == (97 if whole else 98)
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

    def reply(body, n):
        if n == 1:
            second.append(go())
        return right(body, n)

    provider.reply = reply
    assert go() == 0
    assert second == [1]
    assert "another window" in capsys.readouterr().err


# ---------- refusals ----------


@pytest.mark.parametrize("failure", [REFUSED, (200, {"status": "failed", "steps": []})])
def test_only_a_refused_case_can_be_skipped(provider, folder, capsys, failure):
    provider.reply = refuse(IDS[2], failure=failure)
    assert go() == 1
    assert f"--skip {IDS[2]}" in capsys.readouterr().out
    assert go("run", "--skip", IDS[5]) == 1
    assert go("run", "--skip", IDS[2]) == 0
    assert rows(folder)[2]["error"] == "missing" and len(rows(folder)) == 100
    metrics = json.loads((folder / "metrics.json").read_text())["measures"]
    assert metrics["tier_accuracy"]["k"] == 99 and metrics["tier_accuracy"]["n"] == 100
    assert f"Refused by the provider: {IDS[2]}" in (folder / "summary.md").read_text()


@pytest.mark.parametrize(
    "failure", [BUSY, (401, {"error": {"code": "authentication"}})]
)
def test_a_case_that_was_not_refused_cannot_be_skipped(
    provider, folder, failure, capsys
):
    provider.reply = stop_after(2, failure)
    go()
    assert "--skip" not in capsys.readouterr().out
    assert go("run", "--skip", IDS[2]) == 1
    assert len(rows(folder)) == 2


def test_a_failed_reply_is_tried_again_before_it_counts_as_refused(
    provider, folder, waits
):
    right = answers_right()
    provider.reply = lambda body, n: (
        (200, {"status": "failed"}) if n == 2 else right(body, n)
    )
    assert go() == 0
    assert waits == [5] and len(rows(folder)) == 100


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
    location = (400, {"error": {"code": "invalid_request", "message": "location"}})
    provider.reply = stop_after(answered, location)
    assert go() == 1
    out = capsys.readouterr().out
    assert "--skip" not in out and "location" in out
    assert go("run", "--skip", IDS[answered]) == 1
    assert len(rows(folder)) == answered


def test_a_daily_limit_met_while_checking_the_account_is_named(
    provider, folder, capsys
):
    limit = (429, {"error": {"code": "quota_exceeded"}})
    provider.reply = lambda body, n: REFUSED if n == 1 else limit
    assert go() == 1
    out = capsys.readouterr().out
    assert "midnight Pacific" in out and "Check the key" not in out
    assert record(folder)["stopped_at"]["kind"] == "daily"


def test_a_run_with_no_answers_yet_is_not_tied_to_its_first_conditions(
    provider, folder, monkeypatch
):
    provider.reply = lambda body, n: (404, {"error": {"code": "model_not_found"}})
    assert go() == 1
    monkeypatch.setattr(rented, "API_REVISION", "2026-12-01")
    provider.reply = answers_right()
    assert go() == 0


def test_closing_the_key_prompt_ends_quietly(provider, folder):
    def closed():
        raise EOFError

    command = ["run", "--model", "gemini-3.8-flash"]
    assert rented.main(command, ask_key=closed) == 130
    assert provider.requests == []


# ---------- error shapes seen in the documentation and in a live reply ----------


LIVE_SHAPE = [
    {
        "error": {
            "code": 429,
            "message": "You exceeded your current quota",
            "status": "RESOURCE_EXHAUSTED",
            "details": [
                {"violations": [{"quotaId": "RequestsPerMinutePerProject-FreeTier"}]},
                {"retryDelay": "37s"},
            ],
        }
    }
]


@pytest.mark.parametrize(
    "status, body, kind, wait",
    [
        (429, LIVE_SHAPE, "busy", 37),
        (429, json.loads(json.dumps(LIVE_SHAPE).replace("PerMinute", "PerDay")), "daily", 0),
        (429, {"error": {"code": "quota_exceeded"}}, "daily", 0),
        (429, {"error": {"code": "rate_limit_exceeded"}}, "busy", 0),
        (400, {"error": {"code": 400, "message": "API key not valid."}}, "stopped", 0),
        (400, [{"error": {"code": 400, "status": "FAILED_PRECONDITION"}}], "stopped", 0),
        (403, [{"error": {"code": 403, "status": "PERMISSION_DENIED"}}], "stopped", 0),
        (502, b"<html>bad gateway</html>", "busy", 0),
        (500, [], "busy", 0),
        (500, {"error": "words"}, "busy", 0),
    ],
)  # fmt: skip
def test_each_failure_is_read_as_what_it_is(provider, status, body, kind, wait):
    provider.reply = lambda sent, n: (status, body)
    with pytest.raises(rented.NoAnswer) as caught:
        rented.ask_once("gemini-3.8-flash", "hello", KEY)
    assert (caught.value.kind, caught.value.wait) == (kind, wait)


@pytest.mark.parametrize(
    "body", [b"", b"not json", b"[]", b"null", b'{"status": "completed", "steps": [1]}']
)
def test_a_broken_reply_is_not_taken_for_an_answer(provider, body):
    provider.reply = lambda sent, n: (200, body)
    with pytest.raises(rented.NoAnswer) as caught:
        rented.ask_once("gemini-3.8-flash", "hello", KEY)
    assert caught.value.kind == "busy"


def test_no_connection_is_busy(monkeypatch):
    monkeypatch.setattr(rented, "ENDPOINT", "http://127.0.0.1:9/none")
    with pytest.raises(rented.NoAnswer) as caught:
        rented.ask_once("gemini-3.8-flash", "hello", KEY)
    assert caught.value.kind == "busy"


def test_the_account_details_in_an_error_are_shown_but_not_saved(
    provider, folder, capsys
):
    provider.reply = lambda body, n: (
        403,
        {"error": {"code": "permission_denied", "message": "project 998877 is off"}},
    )
    go()
    assert "998877" in capsys.readouterr().out
    assert "998877" not in everything_written(folder)


# ---------- odd but real replies ----------


def test_odd_line_breaks_and_missing_token_counts(provider, folder):
    odd = "first\u2028second\x85third\r\n\U0001f600"
    right = answers_right()
    provider.reply = lambda body, n: (
        finished(odd, usage=False) if n == 1 else right(body, n)
    )
    assert go() == 0
    assert rows(folder)[0]["raw"] == odd
    text = (folder / "summary.md").read_text()
    assert "without a token count, left out of the cost: 1" in text
    # 99 answers x (5,000 sent and 300 written, thinking included)
    assert "$0.48" in text and "$0.97" in text


def test_no_token_counts_means_no_cost_is_claimed(provider, folder):
    provider.reply = lambda body, n: finished("no idea", usage=False)
    assert go() == 0
    text = (folder / "summary.md").read_text()
    assert "not known" in text and "$" not in text


# ---------- the key ----------


@pytest.mark.parametrize(
    "key", ["", "   ", "two words here", "short", "line\nbreak-key"]
)
def test_a_mistyped_key_sends_nothing(provider, folder, key, capsys):
    assert go(key=key) == 1
    assert provider.requests == []
    assert "nothing was sent" in capsys.readouterr().err


def test_the_key_is_only_typed_in_a_terminal(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(KEY))
    with pytest.raises(rented.RentedError, match="terminal"):
        rented.ask_key()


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
    provider.reply = lambda body, n: finished('{"tier": "minimal"}')
    assert go("try") == 0
    sent = provider.requests[0]["input"]
    made_up = SMOKE_PROMPT.split("<<<CASE")[1].split("CASE>>>")[0]
    assert sent == fill(load_exam().prompt_text, made_up)
    assert not any(r["description"].strip() in sent for r in gold_rows())
    assert not folder.exists()
    out = capsys.readouterr().out
    assert "The key works" in out and "100 cases take about" in out


def test_the_trial_says_when_the_key_is_wrong(provider, folder, capsys):
    provider.reply = lambda body, n: (401, {"error": {"code": "authentication"}})
    assert go("try") == 1
    assert "Check the key" in capsys.readouterr().out


def test_the_trial_shows_no_key_and_no_control_characters(provider, folder, capsys):
    provider.reply = lambda body, n: finished(f"your key is {KEY}\x1b[2J")
    assert go("try") == 0
    out = capsys.readouterr().out
    assert "your key is [key]" in out and "\x1b" not in out
