"""P4-C05 acceptance: slice 1 closes end to end (TC-LG-2-01 and the wiring matrix)."""

import re
import subprocess

from conftest import ROOT

from lab import closure

REPORT = ROOT / "results" / "end-to-end" / "report.md"


def test_every_chunk_has_a_complete_learning_entry():
    """TC-LG-2-01: an entry per step with lesson, recap and check questions."""
    assert closure.learning_gaps(ROOT) == []


def test_wiring_matrix_matches_the_code_and_every_row_is_exercised():
    assert closure.wiring_gaps(ROOT) == []


def test_committed_report_shows_a_full_passing_run_on_a_real_commit():
    """A point-in-time record: the checked commit is one in this branch's history."""
    text = REPORT.read_text(encoding="utf-8")
    assert "Model: qwen3.5-0.8b" in text
    assert "Mode: full exam (100 cases)" in text
    assert "Working folder: clean" in text
    assert "Result: every step passed" in text
    assert "| FAIL |" not in text and "| not run |" not in text
    commit = re.search(r"Commit checked: `([0-9a-f]{40})`", text)
    assert commit, "the report must name the commit it checked"
    known = subprocess.run(
        ["git", "merge-base", "--is-ancestor", commit.group(1), "HEAD"],
        cwd=ROOT,
        check=False,
    )
    assert known.returncode == 0, "the checked commit is not in this branch's history"
    for step in closure.STEP_NAMES:
        assert f"| {step} | PASS |" in text, f"missing or failed step: {step}"
