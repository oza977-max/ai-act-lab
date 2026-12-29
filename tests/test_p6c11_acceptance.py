# ruff: noqa: F811  (paths is the P6-C10 fixture, imported)
"""P6-C11 acceptance: `train early-look --passes P` (D-S2-30)."""

import json

from test_p6c10_acceptance import ENTRY, FAKE, paths  # noqa: F401  (the fixture)

from lab import train


def entry(paths, header, name="2026-12-29-03.md"):
    path = paths.notebook / name
    path.write_text(ENTRY.replace("early-look: {n}", header).format(n=200, b=2))
    return path


def run(paths, *argv):
    return train.main(["early-look", *argv], paths=paths, child=FAKE)


def test_five_passes_trains_1000_steps_under_its_own_name(paths, capsys):
    entry(paths, "early-look: 200 p5")
    assert run(paths, "--batches", "2", "--passes", "5") == 0
    out = capsys.readouterr().out
    record = json.loads((paths.results / "early-look-200-p5.json").read_text())
    assert record["status"] == "complete"
    assert record["passes"] == 5 and record["steps"] == 1000
    assert record["final_copy"]["step"] == 1000
    assert len(record["mean_loss"]["by_pass"]) == 5
    assert record["mean_loss"]["first_pass"] > record["mean_loss"]["last_pass"]
    assert (paths.results / "early-look-200-p5-loss.csv").is_file()
    assert (paths.work / "early-look-200-p5" / "adapters" / "step-1000").is_dir()
    assert "--adapter work/early-look-200-p5/adapters/step-1000" in out
    assert "--out results/early-look/200-p5" in out
    assert "--run results/early-look/200-p5/" in out
    assert not (paths.results / "early-look-200.json").exists()


def test_a_two_pass_entry_does_not_count_for_five_passes(paths, capsys):
    entry(paths, "early-look: 200")
    assert run(paths, "--batches", "2", "--passes", "5") == 1
    assert "early-look: 200 p5" in capsys.readouterr().err
    assert not paths.results.exists()


def test_each_look_finds_only_its_own_entry(paths, capsys):
    """Realistic fixture: both entries in one notebook, as in the real one."""
    entry(paths, "early-look: 200", "2026-12-29-02.md")
    five = entry(paths, "early-look: 200 p5", "2026-12-29-03.md")
    assert run(paths, "--batches", "2", "--passes", "5") == 0
    record = json.loads((paths.results / "early-look-200-p5.json").read_text())
    assert record["notebook"].endswith("2026-12-29-03.md")
    assert "## Result" in five.read_text()
    assert "## Result" not in (paths.notebook / "2026-12-29-02.md").read_text()


def test_default_is_two_passes_with_the_old_names(paths, capsys):
    entry(paths, "early-look: 200")
    assert run(paths, "--batches", "2") == 0
    record = json.loads((paths.results / "early-look-200.json").read_text())
    assert record["passes"] == 2 and record["steps"] == 400


def test_passes_out_of_range_are_refused(paths, capsys):
    entry(paths, "early-look: 200 p11")
    for bad in ("0", "11"):
        assert run(paths, "--batches", "2", "--passes", bad) == 1
        assert "--passes" in capsys.readouterr().err
    assert not paths.results.exists()
