"""The README progress block is counted from the repo, not typed by hand."""

import datetime
import importlib.util
import re
import sys

import pytest
from conftest import ROOT

_spec = importlib.util.spec_from_file_location(
    "repo_stats", ROOT / "scripts" / "repo_stats.py"
)
repo_stats = importlib.util.module_from_spec(_spec)
sys.modules["repo_stats"] = repo_stats
_spec.loader.exec_module(repo_stats)


def test_guide_ranges_expand_to_one_row_per_chunk():
    guide = (
        "| P1-C02b Practice fine-tune (owner-run) | P1-C02 | x | y |\n"
        "| P3-C02 to P3-C06 Gold batches 1 to 5 | P2-C01 | x | y |\n"
        "| Chunk | Depends on | Enables | Parallel with |\n"
    )
    assert repo_stats.planned_chunks(guide) == [
        ("P1-C02b", "Practice fine-tune (owner-run)"),
        ("P3-C02", "Gold batch 1"),
        ("P3-C03", "Gold batch 2"),
        ("P3-C04", "Gold batch 3"),
        ("P3-C05", "Gold batch 4"),
        ("P3-C06", "Gold batch 5"),
    ]


def test_handover_reading():
    text = "## Status: Complete\n**Review passes:** [(1, 4), (2, 2), (3, 0)]\n"
    assert repo_stats.read_handover(text) == (True, (4, 2, 0))
    assert repo_stats.read_handover("## Status: In progress\n") == (False, ())


def test_the_newest_version_of_a_handover_counts(tmp_path):
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs/implementation-guide.md").write_text("| P1-C02 A tool | x |\n")
    folder = tmp_path / "build/handovers"
    folder.mkdir(parents=True)
    for name, count in [("", 1), ("-v2", 2), ("-v10", 3)]:
        (folder / f"P1-C02{name}.md").write_text(
            f"## Status: Complete\n**Review passes:** [(1, {count}), (2, 0)]\n"
        )
    (chunk,) = repo_stats.collect(tmp_path)
    assert (chunk.record, chunk.passes) == ("P1-C02-v10", (3, 0))


def test_real_repo_counts_match_the_files():
    chunks = repo_stats.collect(ROOT)
    handovers = {
        re.sub(r"-v\d+$", "", p.stem)
        for p in (ROOT / "build" / "handovers").glob("*.md")
    }
    done = {c.id for c in chunks if c.done}
    assert done <= handovers
    for name in handovers - done:  # a handover not yet complete says so
        assert (
            "## Status: Complete"
            not in (ROOT / "build" / "handovers" / f"{name}.md").read_text()
        )
    # Every recorded review loop converged; batch chunks reviewed as a set record none.
    assert all(c.passes[-1] == 0 for c in chunks if c.done and c.passes)


def test_block_replaces_only_between_markers():
    block = repo_stats.render(
        repo_stats.collect(ROOT), "1 passing", ROOT, datetime.date(2026, 10, 27)
    )
    readme = f"intro\n{repo_stats.START}\nSTALE-BLOCK\n{repo_stats.END}\noutro\n"
    out = repo_stats.replace_block(readme, block)
    assert out.startswith("intro\n") and out.endswith("\noutro\n")
    assert "STALE-BLOCK" not in out and "| Automated tests | 1 passing |" in out
    with pytest.raises(ValueError):
        repo_stats.replace_block("no markers", block)


def test_later_slices_chunks_are_counted_too():
    ids = [c.id for c in repo_stats.collect(ROOT)]
    assert "P4-C05" in ids and "P5-C01" in ids
    assert ids.index("P4-C05") < ids.index("P5-C01"), "slices in order"
    assert len(ids) == len(set(ids)), "no chunk counted twice"
