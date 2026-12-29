"""P6-C10 acceptance: the early look, `train early-look --batches N` (D-S2-28).

Runs the real parent with the stand-in child (tests/fixtures/training/fake_child.py) on
made-up batches whose spot-check records say "accepted": the notebook gate, the
acceptance and fingerprint checks, two passes, one save, and the records it leaves.
"""

import csv
import hashlib
import json
import sys

import pytest
from conftest import ROOT
from p6_batches import example, write_batch

from lab import train

FAKE = [sys.executable, str(ROOT / "tests" / "fixtures" / "training" / "fake_child.py")]

ENTRY = """early-look: {n}
change: trained on batches 1 to {b}
## Prediction

Owner's prediction: 90 out of 100.
"""


def accept(root, batch):
    """A spot-check record that says the batch, as it is now, was accepted."""
    path = root / "data" / "train" / "batches" / f"batch-{batch:02d}.jsonl"
    folder = root / "data" / "train" / "spotcheck"
    folder.mkdir(parents=True, exist_ok=True)
    state = {
        "batch": batch,
        "status": "accepted",
        "rounds": [{"round": 1, "ids": ["TD-0001"]}],
        "corrections": [],
        "owner_decisions": [],
        "accepted_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    (folder / f"batch-{batch:02d}.json").write_text(json.dumps(state))


@pytest.fixture
def paths(tmp_path):
    (tmp_path / "data" / "train" / "batches").mkdir(parents=True)
    for batch in (1, 2):
        start = 100 * (batch - 1) + 1
        write_batch(
            tmp_path,
            [example(n, batch=batch) for n in range(start, start + 100)],
            batch,
        )
        accept(tmp_path, batch)
    p = train.Paths(tmp_path)
    p.notebook.mkdir(parents=True)
    return p


def entry(paths, n=100, b=1):
    path = paths.notebook / f"2026-12-29-0{b}.md"
    path.write_text(ENTRY.format(n=n, b=b))
    return path


def run(paths, *argv):
    return train.main(["early-look", *argv], paths=paths, child=FAKE)


def test_early_look_on_100_trains_two_passes_and_records_it(paths, capsys):
    note = entry(paths)
    assert run(paths, "--batches", "1") == 0
    out = capsys.readouterr().out

    record = json.loads((paths.results / "early-look-100.json").read_text())
    assert record["status"] == "complete" and record["examples"] == 100
    assert record["batches"] == [1] and len(record["batch_sha256"]["1"]) == 64
    assert record["steps"] == 200 and record["passes"] == 2
    assert record["settings"]["learning_rate"] == 1e-4
    assert record["settings"]["layers"] == 6 and record["settings"]["seed"] == 2612
    assert record["validation"] is False
    assert len(record["final_copy"]["adapter_sha256"]) == 64
    assert record["final_copy"]["step"] == 200
    assert record["mean_loss"]["first_pass"] > record["mean_loss"]["second_pass"]
    assert str(paths.root) not in json.dumps(record), "no absolute local paths"

    with (paths.results / "early-look-100-loss.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 200
    copy = paths.work / "early-look-100" / "adapters" / "step-0200"
    assert (copy / "adapters.safetensors").is_file()

    text = note.read_text()
    assert text.startswith(ENTRY.format(n=100, b=1)), (
        "the owner's words stay as written"
    )
    assert "## Result (written by lab.train)" in text
    assert (
        "lab.bakeoff run" in out
        and "--adapter work/early-look-100/adapters/step-0200" in out
    )
    assert "lab.evaluate" in out


def test_early_look_on_200_uses_both_batches(paths, capsys):
    entry(paths, n=200, b=2)
    assert run(paths, "--batches", "2") == 0
    record = json.loads((paths.results / "early-look-200.json").read_text())
    assert record["examples"] == 200 and record["steps"] == 400
    assert record["batches"] == [1, 2]


def test_refuses_without_the_owners_prediction(paths, capsys):
    assert run(paths, "--batches", "1") == 1
    err = capsys.readouterr().err
    assert "early-look: 100" in err and "prediction" in err
    assert not (paths.results / "early-look-100.json").exists()


def test_refuses_a_batch_not_accepted(paths, capsys):
    entry(paths)
    state_path = paths.root / "data" / "train" / "spotcheck" / "batch-01.json"
    state = json.loads(state_path.read_text())
    state["status"] = "sampled"
    state_path.write_text(json.dumps(state))
    assert run(paths, "--batches", "1") == 1
    assert "accepted" in capsys.readouterr().err
    assert not paths.results.exists()


def test_refuses_a_batch_changed_after_acceptance(paths, capsys):
    """Realistic fixture: one byte edited in the batch after the owner accepted it."""
    entry(paths)
    path = paths.root / "data" / "train" / "batches" / "batch-01.jsonl"
    data = path.read_bytes()
    path.write_bytes(data.replace(b"end.", b"end!", 1))
    assert run(paths, "--batches", "1") == 1
    assert "changed since" in capsys.readouterr().err
    assert not paths.results.exists()


def test_refuses_a_never_train_example(paths, capsys):
    entry(paths)
    rows = [example(n, batch=1) for n in range(1, 101)]
    rows[5]["never_train"] = True
    write_batch(paths.root, rows, 1)
    accept(paths.root, 1)
    assert run(paths, "--batches", "1") == 1
    assert "TD-0006" in capsys.readouterr().err


def test_a_look_is_counted_once(paths, capsys):
    entry(paths)
    assert run(paths, "--batches", "1") == 0
    capsys.readouterr()
    assert run(paths, "--batches", "1") == 1
    assert "already" in capsys.readouterr().err


def test_a_stopped_run_still_leaves_its_record(paths, capsys, monkeypatch):
    entry(paths)
    monkeypatch.setenv("FAKE_CHILD_FAIL", "oom")
    assert run(paths, "--batches", "1") == 1
    record = json.loads((paths.results / "early-look-100.json").read_text())
    assert record["status"] != "complete" and record["stop_reason"]
    assert record["final_copy"] is None


def test_a_stopped_attempt_is_kept_when_the_look_is_rerun(paths, capsys, monkeypatch):
    entry(paths)
    monkeypatch.setenv("FAKE_CHILD_FAIL", "oom")
    assert run(paths, "--batches", "1") == 1
    monkeypatch.delenv("FAKE_CHILD_FAIL")
    assert run(paths, "--batches", "1") == 0
    first = json.loads((paths.results / "early-look-100-attempt-1.json").read_text())
    assert first["status"] != "complete"
    assert (
        json.loads((paths.results / "early-look-100.json").read_text())["status"]
        == "complete"
    )
