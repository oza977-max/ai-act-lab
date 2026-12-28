"""P5-C03 acceptance: a rented large model sits the exam (R2-ME-9, ADR-029).

The provider is played by a real web server on this Mac, so the tool's own request code runs.
"""

import json

import pytest

from lab import rented
from tests.rented_server import KEY, answers_right, everything_written, gold_rows


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(rented, "RESULTS_DIR", tmp_path / "rented")
    monkeypatch.setattr(rented, "pause", lambda seconds: None)
    return tmp_path / "rented" / "gemini-3.8-flash"


def run(*extra):
    return rented.main(
        ["run", "--model", "gemini-3.8-flash", *extra], ask_key=lambda: KEY
    )


def test_the_rented_model_is_scored_like_the_small_ones(folder, provider, capsys):
    """TC-R2-ME-9-01."""
    provider.reply = answers_right(wrong={"GC-002", "GC-003"})
    assert run() == 0

    record = json.loads((folder / "run.json").read_text())
    bakeoff = json.loads(
        (rented.ROOT / "results/bakeoff/qwen3.5-0.8b/run.json").read_text()
    )
    assert record["prompt_sha256"] == bakeoff["prompt_sha256"]
    assert record["gold_sha256"] == bakeoff["gold_sha256"]
    assert record["provider"] == "Google"
    assert record["model"] == "gemini-3.8-flash"
    assert record["run_date"]
    assert record["status"] == "complete"

    metrics = json.loads((folder / "metrics.json").read_text())["measures"]
    assert metrics["tier_accuracy"]["k"] == 98
    assert metrics["tier_accuracy"]["low"] < 0.98 < metrics["tier_accuracy"]["high"]

    summary = (folder / "summary.md").read_text()
    for words in ("Tier correct", "Cases answered", "Right when it answered", "95%"):
        assert words in summary
    for difference in ("thinks before", "temperature", "16,384", "can change it"):
        assert difference in summary
    assert "ignored by the model" in (folder / "report.md").read_text()
    assert "100 of 100" in capsys.readouterr().out


def test_a_paused_run_goes_on_without_asking_a_case_twice(folder, provider, capsys):
    """TC-R2-ME-9-02."""
    right = answers_right()
    provider.reply = lambda body, n: (
        right(body, n)
        if n <= 40
        else (429, {"error": {"code": "quota_exceeded", "message": "daily quota"}})
    )
    assert run() == 1
    assert json.loads((folder / "run.json").read_text())["status"] == "stopped"
    assert not (folder / "metrics.json").exists()
    assert "same command" in capsys.readouterr().out

    provider.reply, before = right, len(provider.requests)
    assert run() == 0
    assert len(provider.requests) - before == 60
    rows = [json.loads(line) for line in (folder / "outputs.jsonl").open()]
    assert [r["id"] for r in rows] == [r["id"] for r in gold_rows()]
    assert len({r["input"] for r in provider.requests}) == 100


@pytest.mark.parametrize("status", [200, 401, 429, 500])
def test_the_key_is_never_saved_or_shown(folder, provider, capsys, status):
    """TC-R2-ME-9-03."""
    provider.reply = (
        answers_right()
        if status == 200
        else lambda body, n: (
            status,
            {"error": {"code": KEY, "message": f"the key {KEY} is no good"}},
        )
    )
    run()
    assert provider.headers[0]["x-goog-api-key"] == KEY
    assert KEY not in provider.paths[0]
    screen = capsys.readouterr()
    assert KEY not in screen.out + screen.err + everything_written(folder)


def test_the_verdict_follows_the_rule_fixed_beforehand(folder, provider):
    """TC-R2-ME-9-04: 92% right when it answers, but only 60% answered."""
    ids = [r["id"] for r in gold_rows() if r["gold"]["tier"] != "needs-human-review"]
    provider.reply = answers_right(
        wrong=set(ids[:5]), review={r["id"] for r in gold_rows()} - set(ids[:60])
    )
    assert run() == 0
    summary = (folder / "summary.md").read_text()
    assert "**Not met.**" in summary
    assert "60 of 100" in summary and "75%" in summary
    assert "55 of 60" in summary and "90%" in summary
    assert "was enough" not in summary
