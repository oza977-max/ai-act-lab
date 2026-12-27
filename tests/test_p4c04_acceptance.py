"""P4-C04 acceptance: the comparison table built from the committed bake-off results."""

import subprocess
import sys

from conftest import ROOT


def test_comparison_names_every_candidate_measure_and_licence(tmp_path):
    out = tmp_path / "comparison.md"
    result = subprocess.run(
        [sys.executable, "-m", "lab.compare", "--out", str(out)],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stderr
    text = out.read_text()
    for name in (
        "qwen3.5-0.8b",
        "llama-3.2-1b",
        "gemma-3-1b",
        "minicpm5-1b",
        "eurollm-1.7b-2512",
    ):
        assert f"| {name} |" in text
    for column in ("Tier accuracy (95% interval)", "Valid records", "Share answered",
                   "Answered-case accuracy", "Seconds per case", "Peak memory",
                   "Licence verdict", "Training data"):  # fmt: skip
        assert column in text
    assert "acceptable with conditions" in text
    assert "OLMo" in text and "declined" in text
    assert "100 of 100 identical labels" in text
