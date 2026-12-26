"""P4-C02 acceptance: a real three-case bake-off run, twice, with identical labels.

Skipped automatically when Qwen3.5-0.8B is not in the local cache.
"""

import json
import subprocess
import sys

import pytest
from conftest import ROOT
from test_p1c02_smoke_acceptance import model_cached


def bakeoff(*args):
    return subprocess.run(
        [sys.executable, "-m", "lab.bakeoff", *args],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
        timeout=900,
    )


@pytest.mark.skipif(
    not model_cached(), reason="Qwen3.5-0.8B 4-bit not in the local cache"
)
def test_three_case_run_records_conditions_and_repeats_identically(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    for out in (first, second):
        result = bakeoff(
            "run", "--model", "qwen3.5-0.8b", "--limit", "3", "--out", str(out)
        )
        assert result.returncode == 0, result.stdout[-2000:] + result.stderr[-2000:]
        assert "3 of 3 cases answered" in result.stdout

    run = json.loads((first / "run.json").read_text())
    assert run["status"] == "partial"
    assert run["prompt_version"] == "v3" and run["gold_version"] == "v2"
    assert run["cases_planned"] == 3 and run["cases_answered"] == 3
    assert 0 < run["peak_memory_gb"] < 6.5
    lines = (first / "outputs.jsonl").read_text().splitlines()
    assert len(lines) == 3
    assert all(
        {"id", "raw", "seconds", "peak_memory_gb"} <= set(json.loads(l)) for l in lines
    )

    compared = bakeoff("compare-runs", str(first), str(second))
    assert compared.returncode == 0, compared.stdout
    assert "3 of 3 identical labels" in compared.stdout
