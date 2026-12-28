"""End-to-end closure for slice 1 (P4-C05).

    python -m lab.closure                 the full check, about 15 minutes
    python -m lab.closure --limit 5       a quick trial on the first 5 exam cases

Clones the committed repository into a scratch folder and, inside that copy, runs every
entry point in the wiring matrix of `specs/implementation-guide.md` with the chosen model,
checking, wherever an entry point has a committed result, that it reproduces it; the
others (the smoke test, two training steps, a dates lookup, the gold checks and the commit
guard) are checked to run and behave as expected. Where a tool writes a committed file,
the file is deleted from the copy first, so a tool that silently does nothing fails. It
then audits the wiring matrix against the code and the steps that passed, and checks that
every chunk has a complete learning entry (TC-LG-2-01).

What it does not cover: it runs on this Mac, with the packages already installed in the
project's environment and the model weights already downloaded, so a missing entry in
`requirements.txt` or weights that can no longer be downloaded would not be caught. Only
committed work is checked; the report says if the working folder had other changes.

Only the full exam with the chosen model writes `results/end-to-end/report.md`. A trial,
or another model, writes its report in the scratch folder, so it can never stand in for
the real check.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "results" / "end-to-end" / "report.md"
CHOSEN_MODEL = "qwen3.5-0.8b"  # the owner's choice, D-BO-5 in docs/00-plan.md
GOLD = "data/gold/gold-v2.jsonl"
GUIDE = Path("specs") / "implementation-guide.md"
# Later slices' guides: their modules count as named here; their rows are checked step
# by step by that slice's own end-to-end check (slice 2: P8-C10).
LATER_GUIDES = (Path("specs-002") / "implementation-guide.md",)
LEARNING_INDEX = Path("docs") / "learning" / "README.md"
# The test of the committed report checks this run's own output, so it cannot run inside it.
SELF_TEST = (
    "tests/test_p4c05_acceptance.py"
    "::test_committed_report_shows_a_full_passing_run_on_a_real_commit"
)
PLANTED_TERM = "closure-planted-term-7f3a"

STEP_NAMES = (
    "clean copy",
    "test suite",
    "commit guard",
    "gold check",
    "gold build",
    "prompt build",
    "dates lookup",
    "relabel sample",
    "relabel score",
    "practice prepare",
    "practice training starts",
    "bakeoff smoke",
    "bakeoff run",
    "same answers",
    "evaluate",
    "compare",
    "copy unchanged",
    "wiring audit",
    "learning entries",
)

# The step that exercises each wiring-matrix row, keyed by the row's first entry point.
ROW_STEPS = {
    "python -m lab.evaluate": "evaluate",
    "mlx_lm.lora": "practice training starts",
    "python -m lab.bakeoff smoke": "bakeoff smoke",
    "python -m lab.prompt build": "prompt build",
    "python -m lab.dates lookup": "dates lookup",
    "python -m lab.gold check": "gold build",  # the row covers check and build
    "python -m lab.relabel sample": "relabel score",  # the row covers sample and score
    "python -m lab.bakeoff run": "bakeoff run",
    "python -m lab.compare": "compare",
    "python -m lab.closure": "wiring audit",
    "git pre-commit hook": "commit guard",
    "lab.records": "evaluate",
    "lab.articles": "evaluate",
    "lab.stats": "evaluate",
}
# Rows with two entry points need both steps to pass.
ROW_ALSO = {
    "python -m lab.gold check": "gold check",
    "python -m lab.relabel sample": "relabel sample",
}

LEARNING_SECTIONS = (
    ("lesson before the step", "The lesson before the step"),
    ("'what you just learned' recap", "What you just learned"),
    ("check questions", "Check questions"),
)


class StepFailed(Exception):
    """A step ran but did not reproduce what is committed."""


class StepSkipped(Exception):
    """A step that cannot run in this mode (a trial); the report says why."""


# --- reading the guide and the learning index ----------------------------------------

_RANGE = re.compile(r"P(\d)-C(\d\d)(b?) to P\1-C(\d\d)\b")
_CHUNK = re.compile(r"P\d-C\d\db?\b")


def chunk_ids(text: str) -> set[str]:
    """Chunk IDs named in text; 'P3-C02 to P3-C06' names all five."""
    ids = set(_CHUNK.findall(text))
    for phase, first, _, last in _RANGE.findall(text):
        ids.update(f"P{phase}-C{n:02d}" for n in range(int(first), int(last) + 1))
    return ids


def _section(text: str, heading: str) -> str:
    match = re.search(
        rf"^## {re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
    )
    if not match:
        raise ValueError(f"no '## {heading}' section")
    return match.group(1)


def _table_rows(section: str, what: str) -> list[list[str]]:
    """Body rows of the table in a section (every table line), as stripped cells."""
    rows = []
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", c) for c in cells):
            continue
        rows.append(cells)
    if len(rows) < 2:
        raise ValueError(f"the {what} table has no rows")
    return rows[1:]  # drop the header


def guide_chunks(root: Path) -> set[str]:
    text = (root / GUIDE).read_text(encoding="utf-8")
    ids: set[str] = set()
    for row in _table_rows(_section(text, "Dependency Network"), "dependency"):
        ids |= chunk_ids(row[0])
    if not ids:
        raise ValueError("the dependency table names no chunks")
    return ids


def matrix_rows(root: Path) -> list[list[str]]:
    text = (root / GUIDE).read_text(encoding="utf-8")
    return _table_rows(_section(text, "Wiring matrix"), "wiring matrix")


def row_key(cell: str) -> str:
    quoted = re.search(r"`([^`]+)`", cell)
    return quoted.group(1) if quoted else cell


# --- the learning check (TC-LG-2-01) -------------------------------------------------


def _entry_gaps(text: str) -> list[str]:
    gaps = []
    for what, heading in LEARNING_SECTIONS:
        try:
            body = _section(text, heading).strip()
        except ValueError:
            gaps.append(f"no {what}")
            continue
        if not body:
            gaps.append(f"an empty {what} section")
        elif heading == "Check questions" and not re.search(
            r"^\d+\. \S", body, re.MULTILINE
        ):
            gaps.append("no numbered check question")
    return gaps


def learning_gaps(root: Path) -> list[str]:
    """Every chunk in the guide needs an index row naming it, pointing at a full entry.

    A row names a chunk only inside parentheses, as in "(P4-C05)", so a passing mention
    in the step's title does not count.
    """
    gaps = []
    index = (root / LEARNING_INDEX).read_text(encoding="utf-8")
    covered: dict[str, list[Path]] = {}
    for line in index.splitlines():
        row = re.match(r"\| \[\d{3}\]\(([^)]+\.md)\) \| (.*?) \|", line)
        if not row:
            continue
        for named in re.findall(r"\(([^()]*)\)", row.group(2)):
            for chunk in chunk_ids(named):
                covered.setdefault(chunk, []).append(
                    root / LEARNING_INDEX.parent / row.group(1)
                )
    for chunk in sorted(guide_chunks(root)):
        if chunk not in covered:
            gaps.append(f"{chunk}: no learning entry names this chunk")
            continue
        for path in covered[chunk]:
            if not path.is_file():
                gaps.append(f"{chunk}: {path.name} is listed but missing")
                continue
            gaps += [
                f"{chunk}: {path.name} has {gap}"
                for gap in _entry_gaps(path.read_text("utf-8"))
            ]
    return gaps


# --- the wiring audit ----------------------------------------------------------------


def _imports(root: Path, consumer: str, module: str) -> bool:
    path = root / "lab" / f"{consumer}.py"
    if not path.is_file():
        return False
    pattern = (
        rf"^\s*(from lab\.{module}\b|import lab\.{module}\b|from \.{module}\b"
        rf"|from (lab|\.) import [^\n]*\b{module}\b)"
    )
    return (
        re.search(pattern, path.read_text(encoding="utf-8"), re.MULTILINE) is not None
    )


def row_steps(key: str) -> list[str]:
    steps = [ROW_STEPS[key]] if key in ROW_STEPS else []
    return steps + ([ROW_ALSO[key]] if key in ROW_ALSO else [])


def wiring_gaps(root: Path) -> list[str]:
    """Every matrix row has a step, every lab module is named, declared imports exist."""
    gaps = []
    rows = matrix_rows(root)
    named = set()
    for row in rows:
        named |= set(re.findall(r"\blab\.(\w+)", " ".join(row)))
        for listed in re.findall(r"\(shared: ([^)]*)\)", " ".join(row)):
            named |= {name.strip() for name in listed.split(",")}
    for guide in LATER_GUIDES:
        if (root / guide).exists():
            text = (root / guide).read_text(encoding="utf-8")
            for row in _table_rows(_section(text, "Wiring matrix"), "wiring matrix"):
                named |= set(re.findall(r"\blab\.(\w+)", " ".join(row)))
    for path in sorted((root / "lab").glob("*.py")):
        if path.stem != "__init__" and path.stem not in named:
            gaps.append(f"lab/{path.name} is not in the wiring matrix")
    for row in rows:
        key = row_key(row[0])
        if not row_steps(key):
            gaps.append(f"wiring row '{key}' is exercised by no step")
        modules = set(re.findall(r"\blab\.(\w+)", row[1]))
        cli = re.fullmatch(r"python -m lab\.(\w+).*", key)
        shared = re.fullmatch(r"lab\.(\w+)", key)
        if cli:
            for module in sorted(modules - {cli.group(1)}):
                if not _imports(root, cli.group(1), module):
                    gaps.append(f"lab/{cli.group(1)}.py does not import lab.{module}")
        elif shared:
            listed = re.search(r"\(shared: ([^)]*)\)", row[1])
            for consumer in listed.group(1).split(",") if listed else []:
                consumer = consumer.strip()
                if not _imports(root, consumer, shared.group(1)):
                    gaps.append(
                        f"lab/{consumer}.py does not import lab.{shared.group(1)}"
                    )
    return gaps


def unexercised_rows(root: Path, passed: set[str], auditing: str) -> list[str]:
    """Matrix rows whose step did not pass in this run (the audit itself excepted)."""
    return [
        row_key(row[0])
        for row in matrix_rows(root)
        if any(s not in passed and s != auditing for s in row_steps(row_key(row[0])))
    ]


def dated_duties(lookup_text: str) -> list[str]:
    """The dated duty lines of a `dates lookup` answer (not its notes or sources)."""
    return re.findall(r"^\s+\d{4}-\d\d-\d\d\s+Art\..*$", lookup_text, re.MULTILINE)


# --- comparing a fresh run with the committed one ------------------------------------


def _answers(path: Path) -> dict[str, str]:
    answers = {}
    # Split on real newlines only: model text may hold other line-break characters.
    for line in path.read_text(encoding="utf-8").split("\n"):
        if line.strip():
            item = json.loads(line)
            answers[item["id"]] = item["raw"]
    return answers


def clean_env() -> dict[str, str]:
    """This process's environment without GIT_* variables, so git acts on the copy only."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def compare_answers(committed: Path, fresh: Path) -> tuple[int, int, list[str]]:
    """(identical raw answers, fresh answers, differing or unknown ids)."""
    old, new = _answers(committed), _answers(fresh)
    differing = [i for i, raw in new.items() if old.get(i) != raw]
    return len(new) - len(differing), len(new), differing


# --- running the steps ---------------------------------------------------------------


@dataclass
class Result:
    name: str
    status: str  # PASS, FAIL or not run
    detail: str
    seconds: float = 0.0


@dataclass
class Closure:
    source: Path
    work: Path
    model: str = CHOSEN_MODEL
    limit: int | None = None
    commit: str = ""
    dirty: bool = False
    results: list[Result] = field(default_factory=list)
    passed: set[str] = field(default_factory=set)

    @property
    def official(self) -> bool:
        """Only the full exam with the chosen model is the real check."""
        return self.model == CHOSEN_MODEL and self.limit is None

    @property
    def copy(self) -> Path:
        return self.work / "copy"

    @property
    def run_dir(self) -> Path:
        return self.work / "run"

    def sanitise(self, text: str) -> str:
        text = text.replace(str(self.work), "<scratch>")
        return text.replace(str(Path.home()), "~")

    def sh(self, args: list[str], timeout: float = 600, ok: bool = True) -> str:
        """Run a command inside the copy; with ok, fail the step on a non-zero exit."""
        done = subprocess.run(
            args,
            cwd=self.copy,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=clean_env(),
        )
        if ok and done.returncode != 0:
            tail = (done.stderr.strip() or done.stdout.strip()).splitlines()[-3:]
            raise StepFailed(f"exit {done.returncode}: {' / '.join(tail)}")
        return done.stdout if ok else f"{done.returncode}\n{done.stdout}{done.stderr}"

    def lab(self, *args: str, timeout: float = 600) -> str:
        return self.sh([sys.executable, "-m", *args], timeout=timeout)

    def committed_run(self) -> Path:
        return self.copy / "results" / "bakeoff" / self.model

    def changed(self, *paths: str) -> str:
        return self.sh(["git", "status", "--porcelain", "--", *paths]).strip()

    def rebuilt(self, paths: list[str], what: str) -> None:
        """Fail unless the deleted committed files came back byte for byte."""
        changed = self.changed(*paths)
        if changed:
            raise StepFailed(
                f"{what} not rebuilt identically: {' / '.join(changed.splitlines()[:3])}"
            )

    def delete(self, *paths: str) -> list[str]:
        for path in paths:
            (self.copy / path).unlink()
        return list(paths)

    # Each step returns a one-line detail or raises StepFailed or StepSkipped.

    def clean_copy(self) -> str:
        subprocess.run(
            ["git", "clone", "--quiet", str(self.source), str(self.copy)],
            check=True,
            capture_output=True,
            env=clean_env(),
        )
        self.commit = self.sh(["git", "rev-parse", "HEAD"]).strip()
        status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.source,
            capture_output=True,
            text=True,
            check=True,
            env=clean_env(),
        )
        self.dirty = bool(status.stdout.strip())
        return f"cloned commit {self.commit[:7]}"

    def test_suite(self) -> str:
        out = self.lab(
            "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
            "--deselect", SELF_TEST, timeout=1800,
        )  # fmt: skip
        return out.strip().splitlines()[-1] + " (the test of this report is left out)"

    def commit_guard(self) -> str:
        self.sh(["sh", "scripts/install-hooks.sh"])
        (self.copy / ".private" / "deny-terms.txt").write_text(PLANTED_TERM + "\n")
        planted = self.copy / "closure-planted.txt"
        planted.write_text(f"a line naming {PLANTED_TERM}\n")
        self.sh(["git", "add", planted.name])
        try:
            result = self.sh(
                ["git", "-c", "user.name=closure", "-c", "user.email=closure@example.invalid",
                 "commit", "-q", "-m", "planted"],
                ok=False,
            )  # fmt: skip
            refused = not result.startswith("0\n")
            if not refused:
                self.sh(["git", "reset", "-q", "--soft", "HEAD~1"])
        finally:
            self.sh(["git", "reset", "-q", "--", planted.name])
            planted.unlink()
            (self.copy / ".private" / "deny-terms.txt").write_text("")
        if not refused or "term from the private list" not in result:
            raise StepFailed(
                "the installed hook let a planted private term be committed"
            )
        return "installed the hook; a commit with a planted private term was refused"

    def gold_check(self) -> str:
        sheets = sorted((self.copy / "data" / "gold" / "review").glob("*.csv"))
        if not sheets:
            raise StepFailed("no review sheets found")
        for sheet in sheets:
            self.lab("lab.gold", "check", str(sheet.relative_to(self.copy)))
        return f"{len(sheets)} review sheets pass"

    def gold_build(self) -> str:
        meta = json.loads(
            (self.copy / GOLD.replace(".jsonl", ".meta.json")).read_text("utf-8")
        )
        paths = self.delete(GOLD, GOLD.replace(".jsonl", ".meta.json"))
        self.lab("lab.gold", "build", "--today", meta["build_date"])
        self.rebuilt(paths, "the gold set was")
        return (
            f"gold {meta['gold_version']} rebuilt from the review sheets, byte for byte"
        )

    def prompt_build(self) -> str:
        paths = self.delete("prompts/zero-shot-v3.txt")
        self.lab("lab.prompt", "build")
        self.rebuilt(paths, "prompt v3 was")
        return "prompt v3 rebuilt from the guideline, byte for byte"

    def dates_lookup(self) -> str:
        out = self.lab(
            "lab.dates", "lookup", "--tier", "high-risk", "--route", "annex-iii",
            "--art50", "false", "--today", datetime.date.today().isoformat(),
        )  # fmt: skip
        duties = dated_duties(out)
        if not any(re.search(r"\bArt\. 9\b", line) for line in duties):
            raise StepFailed("a high-risk lookup did not list Article 9")
        return (
            f"high-risk lookup lists {len(duties)} dated duties, Article 9 among them"
        )

    def _relabel_dir(self) -> Path:
        return self.copy / "data" / "gold" / "relabel"

    def _relabel_record(self) -> dict:
        return json.loads(
            (self._relabel_dir() / "record.json").read_text(encoding="utf-8")
        )

    @staticmethod
    def _sheet_cases(path: Path) -> list[tuple[str, str]]:
        import csv

        with path.open(encoding="utf-8", newline="") as f:
            return [(row["id"], row["description"]) for row in csv.DictReader(f)]

    def relabel_sample(self) -> str:
        record = self._relabel_record()
        gold = f"data/gold/gold-{record['gold_version']}"
        out = self.work / "relabel-sample"
        self.lab(
            "lab.relabel", "sample", "--gold", f"{gold}.jsonl", "--meta",
            f"{gold}.meta.json", "--out", str(out), "--today", record["date"],
        )  # fmt: skip
        fresh = json.loads((out / "record.json").read_text(encoding="utf-8"))
        ignore = "date_given_on_command_line"
        if {k: v for k, v in fresh.items() if k != ignore} != {
            k: v for k, v in record.items() if k != ignore
        }:
            raise StepFailed("the blind sample did not pick the same cases")
        if self._sheet_cases(out / "sheet.csv") != self._sheet_cases(
            self._relabel_dir() / "sheet.csv"
        ):
            raise StepFailed(
                "the blind sheet does not show the same cases and descriptions"
            )
        return (
            f"the same {len(fresh['aliases'])} cases and descriptions are picked again"
        )

    def relabel_score(self) -> str:
        record = self._relabel_record()
        out = self.work / "relabel-score"
        out.mkdir()
        for name in ("record.json", "sheet.csv"):
            shutil.copy2(self._relabel_dir() / name, out / name)
        gold = f"data/gold/gold-{record['gold_version']}.jsonl"
        self.lab("lab.relabel", "score", "--gold", gold, "--out", str(out))
        fresh = json.loads((out / "score.json").read_text(encoding="utf-8"))
        committed = json.loads((self._relabel_dir() / "score.json").read_text("utf-8"))
        if fresh != committed:
            raise StepFailed("the re-label score differs from the committed one")
        self.lab("lab.relabel", "settled")
        return f"kappa {fresh['kappa']:.2f} again; every disagreement settled"

    def practice_prepare(self) -> str:
        paths = self.delete(
            "data/practice/mlx/train.jsonl", "data/practice/mlx/valid.jsonl",
            "data/practice/mlx/test.jsonl", "data/practice/heldout.jsonl",
        )  # fmt: skip
        self.lab("lab.practice", "prepare")
        self.rebuilt(paths, "the practice data was")
        return "practice data rebuilt from the benchmark, byte for byte"

    def practice_training_starts(self) -> str:
        """The owner's training command, `python -m lab.practice train`, cut to two steps."""
        adapter = self.work / "adapter"
        self.lab(
            "lab.practice", "train", "--iters", "2", "--steps-per-report", "1",
            "--steps-per-eval", "2", "--val-batches", "2", "--save-every", "2",
            "--adapter-path", str(adapter), timeout=1200,
        )  # fmt: skip
        if not (adapter / "adapters.safetensors").is_file():
            raise StepFailed("training ended without saving an adapter")
        return "the owner's training command ran two steps and saved an adapter (not a training run)"

    def bakeoff_smoke(self) -> str:
        out = self.lab("lab.bakeoff", "smoke", "--model", self.model, timeout=900)
        facts = [
            line.strip()
            for line in out.splitlines()
            if line.startswith(("Answer seconds:", "Peak memory:", "Answer readable"))
        ]
        return "loaded and answered one case; " + "; ".join(facts)

    def bakeoff_run(self) -> str:
        args = ["lab.bakeoff", "run", "--model", self.model, "--out", str(self.run_dir)]
        if self.limit:
            args += ["--limit", str(self.limit)]
        self.lab(*args, timeout=7200)
        run = json.loads((self.run_dir / "run.json").read_text(encoding="utf-8"))
        expected = "partial" if self.limit else "complete"
        if run["status"] != expected or (
            self.limit and run["cases_answered"] != self.limit
        ):
            raise StepFailed(f"the run ended with status {run['status']}")
        return (
            f"{run['cases_answered']} cases, {run['mean_seconds_per_case']} s per case, "
            f"peak {run['peak_memory_gb']} GB"
        )

    def same_answers(self) -> str:
        same, total, differing = compare_answers(
            self.committed_run() / "outputs.jsonl", self.run_dir / "outputs.jsonl"
        )
        if differing:
            raise StepFailed(
                f"{len(differing)} answers differ: {', '.join(differing[:5])}"
            )
        if self.limit:
            return f"trial: the first {total} raw answers match word for word"
        out = self.lab(
            "lab.bakeoff", "compare-runs", str(self.committed_run()), str(self.run_dir)
        ).strip()
        return (
            f"{same} of {total} raw answers match word for word; {out.splitlines()[0]}"
        )

    def evaluate(self) -> str:
        if self.limit:
            raise StepSkipped("trial: the evaluation scores only the full exam")
        self.lab("lab.evaluate", "--gold", GOLD, "--run", str(self.run_dir))
        fresh = json.loads((self.run_dir / "metrics.json").read_text(encoding="utf-8"))
        tier = fresh["measures"]["tier_accuracy"]
        committed = json.loads(
            (self.committed_run() / "metrics.json").read_text(encoding="utf-8")
        )
        if fresh["measures"] != committed["measures"]:
            raise StepFailed("the measures differ from the committed evaluation")
        return (
            f"tier correct {tier['k']} of {tier['n']}; "
            "every measure identical to the committed evaluation"
        )

    def compare(self) -> str:
        paths = self.delete("results/bakeoff/comparison.md")
        self.lab("lab.compare")
        self.rebuilt(paths, "the comparison table was")
        return "comparison table rebuilt from the saved answers, byte for byte"

    def copy_unchanged(self) -> str:
        changed = self.changed()
        if changed:
            raise StepFailed(
                f"files changed in the copy: {' / '.join(changed.splitlines()[:3])}"
            )
        return "no committed file changed during the steps that ran"

    def wiring_audit(self) -> str:
        gaps = wiring_gaps(self.copy)
        missed = unexercised_rows(self.copy, self.passed, "wiring audit")
        gaps += [f"row '{key}': its step did not pass in this run" for key in missed]
        if gaps:
            raise StepFailed("; ".join(gaps))
        return f"{len(matrix_rows(self.copy))} rows, each exercised by a step that passed; every module wired"

    def learning_entries(self) -> str:
        gaps = learning_gaps(self.copy)
        if gaps:
            raise StepFailed("; ".join(gaps))
        return f"{len(guide_chunks(self.copy))} chunks, each with a complete entry"


# Steps that need an earlier step to have passed.
NEEDS = {
    "same answers": "bakeoff run",
    "evaluate": "bakeoff run",
}


def run_closure(closure: Closure, echo: Callable[[str], None] = print) -> list[Result]:
    for n, name in enumerate(STEP_NAMES, start=1):
        needed = "clean copy" if name != "clean copy" else None
        if needed in closure.passed or needed is None:
            needed = NEEDS.get(name)
        if needed and needed not in closure.passed:
            result = Result(name, "not run", f"needs '{needed}' to pass")
        else:
            start = time.monotonic()
            try:
                result = Result(
                    name, "PASS", getattr(closure, name.replace(" ", "_"))()
                )
                closure.passed.add(name)
            except StepSkipped as exc:
                result = Result(name, "not run", str(exc))
            except StepFailed as exc:
                result = Result(name, "FAIL", str(exc))
            # An unexpected crash is a failed step, never a pass.
            except Exception as exc:  # noqa: BLE001
                result = Result(name, "FAIL", f"{type(exc).__name__}: {exc}")
            result.seconds = round(time.monotonic() - start, 1)
        result.detail = closure.sanitise(result.detail).replace("|", "\\|")
        closure.results.append(result)
        echo(
            f"[{n:2d}/{len(STEP_NAMES)}] {name}: {result.status} ({result.seconds} s) {result.detail}"
        )
    return closure.results


def render(closure: Closure, cases: int | None) -> str:
    failed = [r for r in closure.results if r.status != "PASS"]
    if closure.limit:
        mode = f"trial (first {closure.limit} cases; not the full check)"
    else:
        mode = f"full exam ({cases} cases)" if cases else "full exam"
    if closure.model != CHOSEN_MODEL:
        mode += f"; not the chosen model ({CHOSEN_MODEL}), so not the official check"
    lines = [
        "# End-to-end check (slice 1, P4-C05)",
        "",
        "Written by `python -m lab.closure`; do not edit by hand. Every step ran inside a",
        "fresh clone of the commit below, on this Mac, with the packages already installed",
        "in the project's environment and the model weights already downloaded. It does not",
        "show that a new machine could install the packages or download the weights. It",
        "is a record of this commit: later commits are not covered until it is run again.",
        "",
        f"- Commit checked: `{closure.commit}`",
        f"- Date: {datetime.date.today().isoformat()}",
        f"- Model: {closure.model}",
        f"- Mode: {mode}",
        "- Working folder: "
        + (
            "had uncommitted changes, which this check does not cover"
            if closure.dirty
            else "clean (everything checked was committed)"
        ),
        "- Result: "
        + ("every step passed" if not failed else f"{len(failed)} of {len(closure.results)} steps did not pass"),
        "",
        "| Step | Result | Seconds | Detail |",
        "|---|---|---|---|",
    ]  # fmt: skip
    for r in closure.results:
        lines.append(f"| {r.name} | {r.status} | {r.seconds} | {r.detail} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="The slice 1 end-to-end check (P4-C05)."
    )
    parser.add_argument("--model", default=CHOSEN_MODEL)
    parser.add_argument(
        "--limit", type=int, default=None, help="a trial on the first N cases"
    )
    parser.add_argument("--keep", action="store_true", help="keep the scratch folder")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    work = Path(tempfile.mkdtemp(prefix="ai-act-closure-"))
    closure = Closure(ROOT, work, model=args.model, limit=args.limit)
    print(f"Checking the committed repository in a scratch copy: {work}")
    run_closure(closure)
    cases = None
    run_json = closure.run_dir / "run.json"
    if run_json.is_file():
        cases = json.loads(run_json.read_text(encoding="utf-8"))["cases_planned"]
    report = REPORT if closure.official else work / "trial-report.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render(closure, cases), encoding="utf-8")
    ok = all(r.status == "PASS" for r in closure.results)
    if ok and closure.official and not args.keep:
        shutil.rmtree(work, ignore_errors=True)
    print(
        f"\n{'Every step passed' if ok else 'Some steps did not pass'}. Report: {report}"
    )
    if not closure.official:
        print("This was not the official check (a trial or another model).")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
