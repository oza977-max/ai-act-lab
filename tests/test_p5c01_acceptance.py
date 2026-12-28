"""P5-C01 acceptance: the owner's two commands, end to end (ADR-021, ADR-023, ADR-013).

`train memory-test --lines fixture` and `train tracer` run with a stand-in child
process (tests/fixtures/training/fake_child.py) that prints the real child's JSON
lines, so the parent is tested for real: notebook gate, line building, watchdog on
the physical footprint, loss.csv, step folders, fingerprints and records.
"""

import csv
import hashlib
import json
import sys

import pytest
from conftest import ROOT

from lab import train

FAKE = [sys.executable, str(ROOT / "tests" / "fixtures" / "training" / "fake_child.py")]

PREDICTION = """memory-test: 01
change: none
## Prediction
I expect 6 layers to stay under 6.5 GB, at about 5.3 GB.
"""


@pytest.fixture
def paths(tmp_path):
    p = train.Paths(tmp_path)
    p.notebook.mkdir(parents=True)
    return p


def run(paths, *argv, child=FAKE):
    return train.main(list(argv), paths=paths, child=child)


def test_memory_test_refuses_without_a_notebook_prediction(paths, capsys):
    assert run(paths, "memory-test", "--lines", "fixture") == 1
    err = capsys.readouterr().err
    assert "memory-test: 01" in err and "prediction" in err
    assert not paths.results.exists()


def test_memory_test_refuses_an_empty_prediction(paths, capsys):
    (paths.notebook / "2026-12-29-01.md").write_text(
        "memory-test: 01\nchange: none\n## Prediction\n\n"
    )
    assert run(paths, "memory-test", "--lines", "fixture") == 1
    assert "prediction" in capsys.readouterr().err


def test_fixture_memory_test_writes_its_record_and_notebook_result(paths, capsys):
    entry = paths.notebook / "2026-12-29-01.md"
    entry.write_text(PREDICTION)
    assert run(paths, "memory-test", "--lines", "fixture") == 0
    out = capsys.readouterr().out
    assert "passed" in out and "6.5 GB" in out

    record = json.loads((paths.results / "memory-test-01.json").read_text())
    assert record["pass"] is True and record["status"] == "complete"
    assert record["line_source"] == "fixture"
    assert (
        record["settings"]["layers"] == 6
        and record["settings"]["cache_limit_gb"] == 0.25
    )
    assert record["limit_gb"] == 6.5
    assert len(record["steps"]) == 10
    assert all(
        {"step", "train_loss", "peak_memory_gb", "footprint_gb", "seconds"} <= set(s)
        for s in record["steps"]
    )
    assert len(record["lines_sha256"]) == 64
    assert record["tested_length"] == {"line_tokens": 4904, "learning_tokens": 362}
    text = json.dumps(record)
    assert str(paths.root) not in text, "no absolute local paths in a committed record"

    notebook = entry.read_text()
    assert notebook.startswith(PREDICTION), "the owner's words are kept as written"
    assert "## Result" in notebook and "passed" in notebook

    assert run(paths, "memory-test", "--lines", "fixture") == 1, (
        "test 02 needs its own entry"
    )


def test_frozen_lines_wait_for_the_frozen_training_set(paths, capsys):
    (paths.notebook / "2026-12-29-01.md").write_text(PREDICTION)
    assert run(paths, "memory-test", "--lines", "frozen") == 1
    assert "frozen training set" in capsys.readouterr().err


def test_tracer_trains_saves_two_copies_and_logs_the_loss(paths, capsys):
    assert run(paths, "tracer", "--steps", "20", "--save-every", "10") == 0
    work = paths.work / "tracer"
    with (work / "loss.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert [r["step"] for r in rows] == [str(n) for n in range(1, 21)]
    assert list(rows[0]) == [
        "step",
        "train_loss",
        "val_loss",
        "peak_memory_gb",
        "seconds",
    ]
    assert rows[9]["val_loss"] and not rows[8]["val_loss"]

    run_record = json.loads((work / "run.json").read_text())
    assert run_record["status"] == "complete"
    assert [c["step"] for c in run_record["copies"]] == [10, 20]
    for copy in run_record["copies"]:
        folder = work / "adapters" / f"step-{copy['step']:04d}"
        assert sorted(p.name for p in folder.iterdir()) == [
            "adapter_config.json",
            "adapters.safetensors",
        ]
        expected = hashlib.sha256(
            (folder / "adapters.safetensors").read_bytes()
            + (folder / "adapter_config.json").read_bytes()
        ).hexdigest()
        assert copy["adapter_sha256"] == expected
    out = capsys.readouterr().out
    assert "step-0020" in out and "never counted" in out


def test_the_watchdog_stops_a_child_above_the_limit(paths, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_CHILD_HOLD_MB", "200")
    monkeypatch.setenv("FAKE_CHILD_PEAK", "0.1")  # only the footprint is over
    monkeypatch.setattr(train, "LIMIT_GB", 0.3)
    assert run(paths, "tracer", "--steps", "20", "--save-every", "10") == 1
    record = json.loads((paths.work / "tracer" / "run.json").read_text())
    assert record["status"] == "stopped-memory"
    assert "physical footprint" in record["stop_reason"]
    assert "stopped" in capsys.readouterr().err


def test_a_child_error_is_recorded_as_crashed(paths, monkeypatch, capsys):
    monkeypatch.setenv("FAKE_CHILD_FAIL", "1")
    assert run(paths, "tracer", "--steps", "2", "--save-every", "1") == 1
    record = json.loads((paths.work / "tracer" / "run.json").read_text())
    assert record["status"] == "crashed"
    assert "exam instructions" in record["stop_reason"]


def test_the_guard_also_stops_on_the_childs_own_peak(paths, monkeypatch):
    """The footprint is read between moments; mlx's own peak catches a short spike."""
    monkeypatch.setenv("FAKE_CHILD_PEAK", "6.8")
    assert run(paths, "tracer", "--steps", "20", "--save-every", "10") == 1
    record = json.loads((paths.work / "tracer" / "run.json").read_text())
    assert record["status"] == "stopped-memory"
    assert "mlx peak 6.80 GB" in record["stop_reason"]
    with (paths.work / "tracer" / "loss.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 1, (
            "stopped after the first step over the limit"
        )


def test_a_caught_out_of_memory_error_is_stopped_memory_not_crashed(paths, monkeypatch):
    monkeypatch.setenv("FAKE_CHILD_FAIL", "oom")
    assert run(paths, "tracer", "--steps", "2", "--save-every", "1") == 1
    record = json.loads((paths.work / "tracer" / "run.json").read_text())
    assert record["status"] == "stopped-memory"


def test_a_parent_failure_kills_the_child_and_records_the_crash(paths, monkeypatch):
    import os
    import time

    monkeypatch.setenv("FAKE_CHILD_SAVE_MISSING", "1")
    started = time.monotonic()
    assert run(paths, "tracer", "--steps", "2", "--save-every", "1") == 1
    assert time.monotonic() - started < 30, "the parent did not wait for the hung child"
    pid = int((paths.work / "tracer" / "child.pid").read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)
    record = json.loads((paths.work / "tracer" / "run.json").read_text())
    assert record["status"] == "crashed" and "never-written" in record["stop_reason"]
    assert str(paths.root) not in record["stop_reason"]


def test_a_stop_reason_never_carries_local_folder_names(paths, monkeypatch):
    monkeypatch.setenv("FAKE_CHILD_FAIL", "1")
    run(paths, "tracer", "--steps", "2", "--save-every", "1")
    reason = json.loads((paths.work / "tracer" / "run.json").read_text())["stop_reason"]
    assert "exam instructions" in reason and str(paths.root) not in reason


def test_a_memory_test_whose_memory_was_never_read_does_not_pass(paths, monkeypatch):
    (paths.notebook / "2026-12-29-01.md").write_text(PREDICTION)
    monkeypatch.setattr(train, "physical_footprint_gb", lambda pid: None)
    assert run(paths, "memory-test", "--lines", "fixture") == 1
    record = json.loads((paths.results / "memory-test-01.json").read_text())
    assert record["pass"] is False and record["peak_footprint_gb"] is None
    assert "not measured" in (paths.notebook / "2026-12-29-01.md").read_text()


def test_training_lines_need_the_pinned_exam_prompt(paths, monkeypatch, capsys):
    monkeypatch.setattr(train, "BAKEOFF_PROMPT_SHA256", "0" * 64)
    assert run(paths, "tracer", "--steps", "2", "--save-every", "1") == 1
    assert "pinned exam prompt" in capsys.readouterr().err


def test_a_long_error_is_scrubbed_before_it_is_cut(paths, monkeypatch):
    """The 500-character cut must never leave the tail of a local folder name."""
    monkeypatch.setattr(train, "ROOT", paths.root)
    message = str(paths.root / ("x" * 30) / "file.txt") + "a" * 450
    assert len(message) > 500 + 11, "the raw text is cut inside the folder name"
    result = train.run_child(
        [
            sys.executable,
            "-c",
            f"import sys; sys.stderr.write({message!r}); sys.exit(3)",
        ],
        lambda event: None,
        6.5,
    )
    assert result.status == "crashed"
    assert result.stop_reason.startswith("./" + "x" * 30), "scrubbed whole, then cut"
    assert str(paths.root)[-11:] not in result.stop_reason
