"""Unit tests for lab.closure (P4-C05) on small built repositories."""

import json
import subprocess
from pathlib import Path
from typing import ClassVar

import pytest

from lab import closure

GUIDE = """# Guide

## Dependency Network

| Chunk | Depends on |
|---|---|
| P1-C01 Skeleton | none |
| P1-C02b Practice | P1-C01 |
| P3-C02 to P3-C04 Gold batches | P1-C01 |

## Wiring matrix

| Entry point | Consumed modules | Wiring chunk | Demanded by |
|---|---|---|---|
| `python -m lab.evaluate` | `lab.records.validate`, `lab.stats.wilson` | P1-C01 | P1-C01 |
| `lab.records` | (shared: evaluate, gold) | P1-C01 | P1-C01 |
| `python -m lab.closure` | every entry point above | P4-C05 | P4-C05 |

## Build Phases
"""

FULL_ENTRY = """# 001

## The lesson before the step
x
## What you just learned
y
## Check questions
1. z
"""


def make_repo(tmp_path: Path, index_rows: str, guide: str = GUIDE) -> Path:
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "implementation-guide.md").write_text(guide)
    learning = tmp_path / "docs" / "learning"
    learning.mkdir(parents=True)
    (learning / "README.md").write_text(
        "| Entry | Step | Date |\n|---|---|---|\n" + index_rows
    )
    for name in ("001-a.md", "002-b.md", "003-c.md"):
        (learning / name).write_text(FULL_ENTRY)
    lab = tmp_path / "lab"
    lab.mkdir()
    (lab / "__init__.py").write_text("")
    (lab / "evaluate.py").write_text(
        "from lab.records import validate\nfrom lab.stats import wilson\n"
    )
    (lab / "gold.py").write_text("from lab.records import validate\n")
    for name in ("records", "stats", "closure"):
        (lab / f"{name}.py").write_text("")
    return tmp_path


ROWS = (
    "| [001](001-a.md) | First chunk (P1-C01) | 2026 |\n"
    "| [002](002-b.md) | Practice (P1-C02b) | 2026 |\n"
    "| [003](003-c.md) | Gold (P3-C02 to P3-C04, batches) | 2026 |\n"
)


def test_chunk_ids_expand_ranges_and_keep_suffixes():
    assert closure.chunk_ids("P3-C02 to P3-C04 and P1-C02b") == {
        "P3-C02", "P3-C03", "P3-C04", "P1-C02b",
    }  # fmt: skip


def test_complete_repo_has_no_learning_or_wiring_gaps(tmp_path):
    root = make_repo(tmp_path, ROWS)
    assert closure.guide_chunks(root) == {
        "P1-C01", "P1-C02b", "P3-C02", "P3-C03", "P3-C04",
    }  # fmt: skip
    assert closure.learning_gaps(root) == []
    assert closure.wiring_gaps(root) == []


def test_chunk_with_no_entry_is_a_gap(tmp_path):
    root = make_repo(tmp_path, ROWS.replace("P3-C02 to P3-C04", "P3-C02 to P3-C03"))
    assert closure.learning_gaps(root) == ["P3-C04: no learning entry names this chunk"]


@pytest.mark.parametrize(
    ("heading", "gap"),
    [
        ("## The lesson before the step", "no lesson before the step"),
        ("## What you just learned", "no 'what you just learned' recap"),
        ("## Check questions", "no check questions"),
    ],
)
def test_entry_missing_a_section_is_a_gap(tmp_path, heading, gap):
    root = make_repo(tmp_path, ROWS)
    entry = root / "docs" / "learning" / "002-b.md"
    entry.write_text(FULL_ENTRY.replace(heading, "## Something else"))
    assert closure.learning_gaps(root) == [f"P1-C02b: 002-b.md has {gap}"]


def test_listed_entry_file_missing_is_a_gap(tmp_path):
    root = make_repo(tmp_path, ROWS)
    (root / "docs" / "learning" / "001-a.md").unlink()
    assert closure.learning_gaps(root) == ["P1-C01: 001-a.md is listed but missing"]


def test_module_missing_from_matrix_is_a_gap(tmp_path):
    root = make_repo(tmp_path, ROWS)
    (root / "lab" / "orphan.py").write_text("")
    assert closure.wiring_gaps(root) == ["lab/orphan.py is not in the wiring matrix"]


def test_consumed_module_not_imported_is_a_gap(tmp_path):
    root = make_repo(tmp_path, ROWS)
    (root / "lab" / "evaluate.py").write_text("from lab.records import validate\n")
    assert closure.wiring_gaps(root) == ["lab/evaluate.py does not import lab.stats"]


def test_shared_module_consumer_not_importing_is_a_gap(tmp_path):
    root = make_repo(tmp_path, ROWS)
    (root / "lab" / "gold.py").write_text("import json\n")
    assert closure.wiring_gaps(root) == ["lab/gold.py does not import lab.records"]


def test_matrix_row_with_no_step_is_a_gap(tmp_path):
    guide = GUIDE.replace(
        "| `lab.records` |",
        "| `python -m lab.mystery` | none | P9 | P9 |\n| `lab.records` |",
    )
    root = make_repo(tmp_path, ROWS, guide)
    assert closure.wiring_gaps(root) == [
        "wiring row 'python -m lab.mystery' is exercised by no step"
    ]


def test_every_step_name_has_a_method():
    for name in closure.STEP_NAMES:
        assert callable(getattr(closure.Closure, name.replace(" ", "_")))
    assert set(closure.ROW_STEPS.values()) <= set(closure.STEP_NAMES)


def _outputs(path: Path, answers: dict) -> Path:
    path.write_text(
        "".join(json.dumps({"id": k, "raw": v}) + "\n" for k, v in answers.items())
    )
    return path


def test_compare_answers_finds_a_changed_and_an_unknown_answer(tmp_path):
    old = _outputs(
        tmp_path / "old.jsonl", {"GC-001": "a", "GC-002": "b", "GC-003": "c"}
    )
    same = _outputs(tmp_path / "same.jsonl", {"GC-001": "a", "GC-002": "b"})
    assert closure.compare_answers(old, same) == (2, 2, [])
    new = _outputs(
        tmp_path / "new.jsonl", {"GC-001": "a", "GC-002": "B", "GC-009": "x"}
    )
    assert closure.compare_answers(old, new) == (1, 3, ["GC-002", "GC-009"])


class Fake(closure.Closure):
    """Steps that pass or fail on demand, to test the runner and the report."""

    fail: tuple = ()

    def __getattribute__(self, name):
        if name.replace("_", " ") in closure.STEP_NAMES:

            def step():
                if name.replace("_", " ") in self.fail:
                    raise closure.StepFailed(f"broke in {self.work}/x | y")
                if name == "clean_copy":
                    self.commit = "a" * 40
                return "ok"

            return step
        return super().__getattribute__(name)


def test_a_failed_run_marks_its_dependants_not_run_and_hides_paths(tmp_path):
    fake = Fake(tmp_path, tmp_path / "work")
    fake.fail = ("bakeoff run",)
    results = {r.name: r for r in closure.run_closure(fake, echo=lambda _: None)}
    assert results["bakeoff run"].status == "FAIL"
    assert results["bakeoff run"].detail == "broke in <scratch>/x \\| y"
    assert results["same answers"].status == "not run"
    assert results["evaluate"].status == "not run"
    assert results["compare"].status == "PASS"
    text = closure.render(fake, 100)
    assert "Result: 3 of 19 steps did not pass" in text
    assert "| evaluate | not run |" in text


def test_a_failed_clone_stops_every_later_step(tmp_path):
    fake = Fake(tmp_path, tmp_path / "work")
    fake.fail = ("clean copy",)
    results = closure.run_closure(fake, echo=lambda _: None)
    assert [r.status for r in results] == ["FAIL"] + ["not run"] * 18


def test_report_says_full_or_trial_honestly(tmp_path):
    fake = Fake(tmp_path, tmp_path / "work")
    closure.run_closure(fake, echo=lambda _: None)
    full = closure.render(fake, 100)
    assert "Mode: full exam (100 cases)" in full
    assert "Result: every step passed" in full
    assert f"Commit checked: `{'a' * 40}`" in full
    fake.limit = 5
    trial = closure.render(fake, 5)
    assert "Mode: trial (first 5 cases; not the full check)" in trial
    fake.dirty = True
    assert "had uncommitted changes" in closure.render(fake, 5)


def test_a_trial_does_not_pretend_to_evaluate(tmp_path):
    trial = closure.Closure(tmp_path, tmp_path / "work", limit=3)
    with pytest.raises(closure.StepSkipped, match="only the full exam"):
        trial.evaluate()


def test_a_skipped_step_is_reported_not_run(tmp_path):
    class Skips(Fake):
        def __getattribute__(self, name):
            if name == "evaluate":

                def step():
                    raise closure.StepSkipped("trial: not scored")

                return step
            return super().__getattribute__(name)

    results = {
        r.name: r
        for r in closure.run_closure(
            Skips(tmp_path, tmp_path / "w"), echo=lambda _: None
        )
    }
    assert (results["evaluate"].status, results["evaluate"].detail) == (
        "not run",
        "trial: not scored",
    )


# --- real step bodies, with the lab tools stubbed ------------------------------------


def _git(cwd, *args):
    subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        env=closure.clean_env(),
    )


class Stub(closure.Closure):
    """A real Closure whose `python -m lab...` calls run Python stand-ins."""

    tools: ClassVar[dict] = {}

    def lab(self, *args, timeout=600):
        return self.tools[args[0]](self, *args[1:])


def stub_copy(tmp_path, files: dict) -> Stub:
    c = Stub(tmp_path, tmp_path / "work")
    c.tools = {}
    c.copy.mkdir(parents=True)
    for name, text in files.items():
        (c.copy / name).parent.mkdir(parents=True, exist_ok=True)
        (c.copy / name).write_text(text)
    _git(c.copy, "init", "-q")
    _git(c.copy, "add", "-A")
    _git(c.copy, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "commit", "-q", "-m", "x")  # fmt: skip
    return c


PRACTICE = {
    f"data/practice/mlx/{n}.jsonl": f"{n}\n" for n in ("train", "valid", "test")
}
PRACTICE["data/practice/heldout.jsonl"] = "held\n"


def test_practice_prepare_that_does_nothing_fails(tmp_path):
    c = stub_copy(tmp_path, PRACTICE)
    c.tools["lab.practice"] = lambda self, *a: ""
    with pytest.raises(closure.StepFailed, match="not rebuilt identically"):
        c.practice_prepare()


def test_practice_prepare_that_rebuilds_passes_and_one_that_differs_fails(tmp_path):
    c = stub_copy(tmp_path, PRACTICE)

    def rebuild(self, *a, extra=""):
        for name, text in PRACTICE.items():
            (self.copy / name).write_text(text + extra)
        return ""

    c.tools["lab.practice"] = rebuild
    assert "byte for byte" in c.practice_prepare()
    c.tools["lab.practice"] = lambda self, *a: rebuild(self, extra="changed")
    with pytest.raises(closure.StepFailed, match="not rebuilt identically"):
        c.practice_prepare()


def test_compare_that_writes_nothing_fails(tmp_path):
    c = stub_copy(tmp_path, {"results/bakeoff/comparison.md": "table\n"})
    c.tools["lab.compare"] = lambda self, *a: ""
    with pytest.raises(closure.StepFailed, match="comparison table was not rebuilt"):
        c.compare()


def test_copy_unchanged_sees_a_changed_file(tmp_path):
    c = stub_copy(tmp_path, {"a.txt": "a\n"})
    assert "no committed file changed" in c.copy_unchanged()
    (c.copy / "a.txt").write_text("b\n")
    with pytest.raises(closure.StepFailed, match="a.txt"):
        c.copy_unchanged()


def _run_files(c, status="complete", answered=3, measures=None):
    c.run_dir.mkdir(parents=True, exist_ok=True)
    (c.run_dir / "run.json").write_text(json.dumps({
        "status": status, "cases_answered": answered, "cases_planned": 3,
        "mean_seconds_per_case": 5.0, "peak_memory_gb": 1.7,
    }))  # fmt: skip
    (c.run_dir / "metrics.json").write_text(
        json.dumps({"measures": measures or {"tier_accuracy": {"k": 0, "n": 3}}})
    )


def test_a_full_run_that_ends_partial_fails(tmp_path):
    c = stub_copy(tmp_path, {"a.txt": "a"})
    c.tools["lab.bakeoff"] = lambda self, *a: _run_files(self, status="partial") or ""
    with pytest.raises(closure.StepFailed, match="status partial"):
        c.bakeoff_run()
    c.limit = 3
    assert c.bakeoff_run().startswith("3 cases")


def _committed_run(answers, measures):
    run = "results/bakeoff/qwen3.5-0.8b"
    return {
        f"{run}/outputs.jsonl": "".join(json.dumps({"id": k, "raw": v}) + "\n" for k, v in answers.items()),
        f"{run}/metrics.json": json.dumps({"measures": measures}),
    }  # fmt: skip


def test_same_answers_fails_on_one_changed_answer_and_calls_compare_runs(tmp_path):
    c = stub_copy(tmp_path, _committed_run({"GC-001": "a", "GC-002": "b"}, {}))
    c.run_dir.mkdir(parents=True)
    _outputs(c.run_dir / "outputs.jsonl", {"GC-001": "a", "GC-002": "b"})
    calls = []
    c.tools["lab.bakeoff"] = lambda self, *a: (
        calls.append(a) or "2 of 2 identical labels\n"
    )
    assert "2 of 2 raw answers match" in c.same_answers()
    assert calls and calls[0][0] == "compare-runs"
    _outputs(c.run_dir / "outputs.jsonl", {"GC-001": "a", "GC-002": "B"})
    with pytest.raises(closure.StepFailed, match="1 answers differ: GC-002"):
        c.same_answers()


def test_answers_split_only_on_real_newlines(tmp_path):
    path = tmp_path / "o.jsonl"
    path.write_text(
        json.dumps({"id": "GC-001", "raw": "x\u2028y"}, ensure_ascii=False) + "\n"
    )
    assert closure._answers(path) == {"GC-001": "x\u2028y"}


def test_evaluate_fails_when_any_measure_differs(tmp_path):
    good = {"tier_accuracy": {"k": 0, "n": 3}, "share_answered": {"k": 1}}
    c = stub_copy(tmp_path, _committed_run({}, good))
    c.tools["lab.evaluate"] = lambda self, *a: _run_files(self, measures=good) or ""
    assert "every measure identical" in c.evaluate()
    bad = {**good, "share_answered": {"k": 2}}
    c.tools["lab.evaluate"] = lambda self, *a: _run_files(self, measures=bad) or ""
    with pytest.raises(closure.StepFailed, match="measures differ"):
        c.evaluate()


RELABEL = {
    "data/gold/relabel/record.json": json.dumps(
        {
            "seed": 1,
            "date": "2026-12-26",
            "date_given_on_command_line": False,
            "aliases": {"R01": "GC-001"},
            "gold_version": "v1",
        }
    ),
    "data/gold/relabel/sheet.csv": "id,description,relabel_tier,note\nR01,A case,minimal,\n",
}


def test_relabel_sample_fails_on_a_different_description(tmp_path):
    c = stub_copy(tmp_path, RELABEL)

    def sample(self, *args, description="A case"):
        out = Path(args[args.index("--out") + 1])
        out.mkdir(parents=True, exist_ok=True)
        record = json.loads(RELABEL["data/gold/relabel/record.json"])
        record["date_given_on_command_line"] = True
        (out / "record.json").write_text(json.dumps(record))
        (out / "sheet.csv").write_text(
            f"id,description,relabel_tier,note\nR01,{description},,\n"
        )
        return ""

    c.tools["lab.relabel"] = sample
    assert "the same 1 cases" in c.relabel_sample()
    shutil_rm = __import__("shutil").rmtree
    shutil_rm(c.work / "relabel-sample")
    c.tools["lab.relabel"] = lambda self, *a: sample(self, *a, description="Other")
    with pytest.raises(closure.StepFailed, match="same cases and descriptions"):
        c.relabel_sample()


def test_wiring_audit_fails_when_a_rows_step_did_not_pass(tmp_path):
    root = make_repo(tmp_path, ROWS)
    c = closure.Closure(tmp_path, tmp_path)
    (tmp_path / "copy").symlink_to(root, target_is_directory=True)
    c.passed = {"evaluate"}
    assert "each exercised by a step that passed" in c.wiring_audit()
    c.passed = set()
    with pytest.raises(
        closure.StepFailed, match="python -m lab.evaluate': its step did not pass"
    ):
        c.wiring_audit()


def test_empty_tables_fail_instead_of_passing_with_zero(tmp_path):
    root = make_repo(tmp_path, ROWS, GUIDE.replace("| P1-C01 Skeleton | none |\n", "")
                     .replace("| P1-C02b Practice | P1-C01 |\n", "")
                     .replace("| P3-C02 to P3-C04 Gold batches | P1-C01 |\n", ""))  # fmt: skip
    with pytest.raises(ValueError, match="dependency table has no rows"):
        closure.learning_gaps(root)


def test_index_names_a_chunk_only_in_parentheses(tmp_path):
    rows = ROWS.replace("First chunk (P1-C01)", "Before P1-C01")
    root = make_repo(tmp_path, rows)
    assert closure.learning_gaps(root) == ["P1-C01: no learning entry names this chunk"]


def test_empty_sections_and_unnumbered_questions_are_gaps(tmp_path):
    root = make_repo(tmp_path, ROWS)
    entry = root / "docs" / "learning" / "001-a.md"
    entry.write_text(FULL_ENTRY.replace("x\n", "").replace("1. z", "z"))
    assert closure.learning_gaps(root) == [
        "P1-C01: 001-a.md has an empty lesson before the step section",
        "P1-C01: 001-a.md has no numbered check question",
    ]


def test_only_the_full_chosen_model_run_writes_the_official_report(
    tmp_path, monkeypatch
):
    official = tmp_path / "official" / "report.md"
    monkeypatch.setattr(closure, "REPORT", official)
    monkeypatch.setattr(closure.tempfile, "mkdtemp", lambda prefix: str(tmp_path / "w"))
    (tmp_path / "w").mkdir()

    def fake_run(c, echo=print):
        c.commit = "b" * 40
        c.results = [closure.Result(n, "PASS", "ok") for n in closure.STEP_NAMES]
        return c.results

    monkeypatch.setattr(closure, "run_closure", fake_run)
    assert closure.main(["--limit", "3"]) == 0
    assert not official.exists() and (tmp_path / "w" / "trial-report.md").is_file()
    assert closure.main(["--model", "gemma-3-1b"]) == 0
    assert not official.exists()
    assert "not the official check" in (tmp_path / "w" / "trial-report.md").read_text()
    assert closure.main([]) == 0
    assert "Model: qwen3.5-0.8b" in official.read_text()


def test_gold_and_prompt_builds_that_do_nothing_fail(tmp_path):
    c = stub_copy(tmp_path, {
        "data/gold/gold-v2.jsonl": "{}\n",
        "data/gold/gold-v2.meta.json": json.dumps({"build_date": "2026-12-26", "gold_version": "v2"}),
        "prompts/zero-shot-v3.txt": "prompt\n",
    })  # fmt: skip
    c.tools["lab.gold"] = lambda self, *a: ""
    c.tools["lab.prompt"] = lambda self, *a: ""
    with pytest.raises(closure.StepFailed, match="gold set was not rebuilt"):
        c.gold_build()
    with pytest.raises(closure.StepFailed, match="prompt v3 was not rebuilt"):
        c.prompt_build()


def _guard_copy(tmp_path, permissive=False):
    from conftest import ROOT

    scripts = {
        name: (ROOT / "scripts" / name).read_text()
        for name in ("install-hooks.sh", "confidentiality-check.sh")
    }
    if permissive:
        scripts["install-hooks.sh"] = (
            "#!/bin/sh\nroot=$(git rev-parse --show-toplevel)\n"
            'printf "#!/bin/sh\\nexit 0\\n" > "$root/.git/hooks/pre-commit"\n'
            'chmod +x "$root/.git/hooks/pre-commit"\nmkdir -p "$root/.private"\n'
        )
    files = {f"scripts/{k}": v for k, v in scripts.items()}
    files[".gitignore"] = ".private/\n"
    return stub_copy(tmp_path, files)


def _head(c):
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=c.copy, capture_output=True, text=True,
        check=True, env=closure.clean_env(),
    ).stdout  # fmt: skip


def test_commit_guard_passes_with_the_real_hook_and_leaves_the_copy_clean(tmp_path):
    c = _guard_copy(tmp_path)
    before = _head(c)
    assert "was refused" in c.commit_guard()
    assert _head(c) == before
    assert c.changed() == ""


def test_commit_guard_fails_when_the_hook_lets_the_term_through(tmp_path):
    c = _guard_copy(tmp_path, permissive=True)
    before = _head(c)
    with pytest.raises(
        closure.StepFailed, match="let a planted private term be committed"
    ):
        c.commit_guard()
    assert _head(c) == before
    assert c.changed() == ""


def test_clean_copy_records_the_commit_and_a_dirty_source(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "a.txt").write_text("a\n")
    _git(source, "init", "-q")
    _git(source, "add", "-A")
    _git(source, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "commit", "-q", "-m", "x")  # fmt: skip
    c = closure.Closure(source, tmp_path / "work")
    (tmp_path / "work").mkdir()
    c.clean_copy()
    assert len(c.commit) == 40 and not c.dirty
    (source / "a.txt").write_text("changed\n")
    c2 = closure.Closure(source, tmp_path / "work2")
    (tmp_path / "work2").mkdir()
    c2.clean_copy()
    assert c2.dirty
    assert "had uncommitted changes" in closure.render(c2, 100)


def test_dated_duties_ignore_notes_and_sources_and_article_90():
    text = (
        "high-risk / annex-iii / Article 50 flag: any\n"
        "  2025-02-02  Art. 4  AI literacy\n"
        "  2027-12-02  Art. 90  Something else\n"
        "Note: a note\nSource: a source\n"
    )
    duties = closure.dated_duties(text)
    assert len(duties) == 2
    c = closure.Closure(Path("."), Path("."))
    c.lab = lambda *a, **k: text
    with pytest.raises(closure.StepFailed, match="did not list Article 9"):
        c.dates_lookup()


def test_an_unexpected_crash_is_a_failed_step(tmp_path):
    class Crashes(Fake):
        def __getattribute__(self, name):
            if name == "test_suite":
                return lambda: {}["missing"]
            return super().__getattribute__(name)

    results = {
        r.name: r
        for r in closure.run_closure(
            Crashes(tmp_path, tmp_path / "w"), echo=lambda _: None
        )
    }
    assert results["test suite"].status == "FAIL"
    assert results["test suite"].detail.startswith("KeyError")


def test_relabel_score_fails_on_a_different_score_and_runs_settled(tmp_path):
    files = dict(RELABEL)
    files["data/gold/relabel/score.json"] = json.dumps({"kappa": 0.92, "n": 20})
    c = stub_copy(tmp_path, files)
    calls = []

    def relabel(self, command, *args, kappa=0.92):
        calls.append(command)
        if command == "score":
            out = Path(args[args.index("--out") + 1])
            (out / "score.json").write_text(json.dumps({"kappa": kappa, "n": 20}))
        return ""

    c.tools["lab.relabel"] = relabel
    assert "kappa 0.92 again" in c.relabel_score()
    assert calls == ["score", "settled"]
    __import__("shutil").rmtree(c.work / "relabel-score")
    c.tools["lab.relabel"] = lambda self, cmd, *a: relabel(self, cmd, *a, kappa=0.5)
    with pytest.raises(closure.StepFailed, match="score differs"):
        c.relabel_score()


def test_training_that_saves_no_adapter_fails(tmp_path):
    c = stub_copy(tmp_path, {"a.txt": "a"})
    seen = []

    def train(self, *args, save=True):
        seen.append(args)
        if save:
            out = Path(args[args.index("--adapter-path") + 1])
            out.mkdir(parents=True)
            (out / "adapters.safetensors").write_text("w")
        return ""

    c.tools["lab.practice"] = lambda self, *a: train(self, *a, save=False)
    with pytest.raises(closure.StepFailed, match="without saving an adapter"):
        c.practice_training_starts()
    c.tools["lab.practice"] = train
    assert "two steps" in c.practice_training_starts()
    assert seen[-1][:3] == ("train", "--iters", "2")


def test_gold_check_checks_every_sheet_and_fails_with_none(tmp_path):
    c = stub_copy(
        tmp_path,
        {"data/gold/review/batch-01.csv": "x", "data/gold/review/batch-02.csv": "y"},
    )
    checked = []
    c.tools["lab.gold"] = lambda self, cmd, sheet: checked.append((cmd, sheet)) or ""
    assert c.gold_check() == "2 review sheets pass"
    assert checked == [
        ("check", "data/gold/review/batch-01.csv"),
        ("check", "data/gold/review/batch-02.csv"),
    ]

    def refuses(self, cmd, sheet):
        raise closure.StepFailed("exit 1: bad sheet")

    c.tools["lab.gold"] = refuses
    with pytest.raises(closure.StepFailed, match="bad sheet"):
        c.gold_check()
    empty = stub_copy(tmp_path / "e", {"a.txt": "a"})
    with pytest.raises(closure.StepFailed, match="no review sheets"):
        empty.gold_check()


def test_relabel_sample_fails_on_a_different_case_mapping(tmp_path):
    c = stub_copy(tmp_path, RELABEL)

    def sample(self, *args):
        out = Path(args[args.index("--out") + 1])
        out.mkdir(parents=True)
        record = json.loads(RELABEL["data/gold/relabel/record.json"])
        record["aliases"] = {"R01": "GC-099"}
        (out / "record.json").write_text(json.dumps(record))
        (out / "sheet.csv").write_text(RELABEL["data/gold/relabel/sheet.csv"])
        return ""

    c.tools["lab.relabel"] = sample
    with pytest.raises(closure.StepFailed, match="did not pick the same cases"):
        c.relabel_sample()


def test_a_trial_that_answers_fewer_cases_than_asked_fails(tmp_path):
    c = stub_copy(tmp_path, {"a.txt": "a"})
    c.limit = 5
    c.tools["lab.bakeoff"] = lambda self, *a: (
        _run_files(self, status="partial", answered=3) or ""
    )
    with pytest.raises(closure.StepFailed, match="status partial"):
        c.bakeoff_run()
