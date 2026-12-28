"""P5-C03 acceptance: a rented large model sits the exam (R2-ME-9, ADR-029).

Only the Claude Code app is played by a stand-in; everything from the command to the summary runs.
"""

import json

import pytest

from lab import rented
from tests.rented_app import (
    MODEL,
    answers_right,
    everything_written,
    failed,
    finished,
    gold_rows,
)


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(rented, "RESULTS_DIR", tmp_path / "rented")
    monkeypatch.setattr(rented, "pause", lambda seconds: None)
    return tmp_path / "rented" / MODEL


def run(*extra):
    return rented.main(["run", "--model", MODEL, *extra])


def test_the_rented_model_is_scored_like_the_small_ones(folder, provider):
    """TC-R2-ME-9-01."""
    by = {
        who: [r["id"] for r in gold_rows() if r["decided_by"] == who]
        for who in ("owner", "claude")
    }
    sure = [r["id"] for r in gold_rows() if r["gold"]["tier"] != "needs-human-review"]
    wrong = [i for i in by["owner"] if i in sure][:2]
    provider.reply = answers_right(wrong=wrong)
    assert run() == 0

    record = json.loads((folder / "run.json").read_text())
    bakeoff = json.loads(
        (rented.ROOT / "results/bakeoff/qwen3.5-0.8b/run.json").read_text()
    )
    assert record["prompt_sha256"] == bakeoff["prompt_sha256"]
    assert record["gold_sha256"] == bakeoff["gold_sha256"]
    assert record["provider"] == "Anthropic" and record["model"] == MODEL
    assert record["app_versions"] == ["2.1.288 (Claude Code)"]
    assert record["run_date"] and record["status"] == "complete"

    metrics = json.loads((folder / "metrics.json").read_text())["measures"]
    assert metrics["tier_accuracy"]["k"] == 98
    assert metrics["tier_accuracy"]["low"] < 0.98 < metrics["tier_accuracy"]["high"]

    summary = (folder / "summary.md").read_text()
    for words in ("Tier correct", "Cases answered", "Right when it answered", "95%"):
        assert words in summary
    for difference in (
        "thinks before",
        "temperature",
        "own short text",
        "can change it",
    ):
        assert difference in summary
    # the conflict, and the owner's answers apart from Claude's
    assert "drafted" in summary and "54 of the 100" in summary
    n = {who: len([i for i in by[who] if i in sure]) for who in by}
    assert f"| Decided by the owner (46) | 44 of 46 | {n['owner'] - 2} of" in summary
    assert "| Decided by Claude (54) | 54 of 54 |" in summary
    assert n["claude"]


def test_a_paused_run_goes_on_without_asking_a_case_twice(folder, provider, capsys):
    """TC-R2-ME-9-02."""
    right = answers_right()
    limit = failed("You've hit your limit \u00b7 resets 3pm", 429)
    provider.reply = lambda prompt, n: right(prompt, n) if n <= 40 else limit
    assert run() == 1
    assert "same command" in capsys.readouterr().out
    assert not (folder / "metrics.json").exists()
    provider.reply = right
    before = len(provider.prompts)
    assert run() == 0
    assert len(provider.prompts) - before == 60
    lines = (folder / "outputs.jsonl").read_text().strip().split("\n")
    assert len({json.loads(line)["id"] for line in lines}) == len(lines) == 100


@pytest.mark.parametrize("works", [True, False])
def test_no_account_detail_is_saved_and_no_key_is_used(
    folder, provider, monkeypatch, works
):
    """TC-R2-ME-9-03."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "made-up-key")
    right = answers_right()
    address = "someone@example.invalid"
    if works:
        provider.reply = lambda prompt, n: (
            finished(f"I see {address}") if n == 1 else right(prompt, n)
        )
    else:
        provider.reply = lambda prompt, n: failed(f"account {address} is off", 403)
    run()
    written = everything_written(folder)
    assert address not in written and "made-up-session" not in written
    assert "made-up-key" not in written
    assert not any(
        "KEY" in name or "TOKEN" in name for name in provider.settings[0]["env"]
    )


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
