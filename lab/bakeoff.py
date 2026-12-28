"""Run candidate models on this Mac (specs/data-and-evaluation.md, ADR-007 to ADR-009).

Commands:
    python -m lab.bakeoff smoke --model <slug>    one sample case, prints time and memory
    python -m lab.bakeoff run --model <slug>      the bake-off exam: 100 gold cases
    python -m lab.bakeoff compare-runs <A> <B>    are two runs' labels identical? (BO-7)

Each model runs in a child process, so running out of memory ends only the
child; the parent records why (ADR-007).
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.metadata
import json
import os
import re
import signal
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from lab import seal
from lab.prompt import _stamp, description_problems, fill, render_chat
from lab.records import parse_answer

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "data" / "models.toml"
# Builds this project converts itself (ADR-008 still applies): outside the repository.
LOCAL_BUILD_DIR = Path.home() / ".cache" / "ai-act-lab" / "models"
RESULTS_DIR = ROOT / "results" / "bakeoff"
# Slice 1 evidence folders a tuned copy is never scored into (P5-C01).
EVIDENCE_DIRS = (RESULTS_DIR, ROOT / "results" / "bakeoff-repeat")
# The bake-off exam is pinned: every candidate gets this prompt and this gold set (BO-2).
BAKEOFF_PROMPT = ROOT / "prompts" / "zero-shot-v3.txt"
BAKEOFF_PROMPT_SHA256 = (
    "68a5cc66408b69a5e1e1f1bf3cb6ea958e349174981b4cd7ce5d6f58f3c0a3cf"
)
BAKEOFF_GOLD = ROOT / "data" / "gold" / "gold-v2.jsonl"
WORK_DIR = ROOT / "work"  # derived files and trials, git-ignored (specs-002 ADR-024)
ADAPTER_FILE = "adapters.safetensors"  # a saved copy's step folder (specs-002 ADR-013)
CONFIG_FILE = "adapter_config.json"
RUN_FILES = ("outputs.jsonl", "run.json", "excluded.md", "loaded.json")
# Files an earlier run or its evaluation left; --replace deletes them all.
STALE_PATTERNS = (
    *RUN_FILES,
    "metrics.json",
    "report.md",
    "paired-vs-*.md",
)
OWN_TEMPORARIES = (
    "run.partial",
    "loaded.partial",
)  # what _write_json leaves if cut off
POLL_SECONDS = 5
MEMORY_LIMIT_GB = 6.5
MAX_TOKENS = 400
OVER_MEMORY_EXIT = 3
SLUG_PATTERN = re.compile(r"^[a-z0-9._-]+$")
REVISION_PATTERN = re.compile(r"^[0-9a-f]{40}$")
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
FORBIDDEN_SUFFIXES = (
    ".py", ".bin", ".pt", ".pth", ".pkl", ".pickle", ".ckpt", ".npz", ".so", ".dylib", ".gguf",
)  # fmt: skip
RESERVED_TEMPLATE_KEYS = (
    "add_generation_prompt",
    "tokenize",
    "conversation",
    "messages",
)
REQUIRED_KEYS = (
    "repo", "revision", "original_model", "card_url", "licence", "parameters",
    "quantisation", "developer", "jurisdiction", "training_data_disclosure",
    "converted_with", "checked_on", "template", "weights",
)  # fmt: skip
RESULT_KEYS = ("load_seconds", "answer_seconds", "peak_memory_gb")

# Interim prompt for the smoke test only; the real prompt is generated from the
# guideline in P2-C02 (ADR-006).
SMOKE_PROMPT = (
    "Classify the AI system below under the EU AI Act. Answer with one JSON object "
    "and nothing else, with the fields: tier (one of prohibited, high-risk, "
    "transparency-only, minimal, out-of-scope, needs-human-review), route, "
    "annex_iii_area, annex_iii_point, annex_i_legislation, art50_flag, articles, "
    "review_reason, reason (one sentence).\n\n"
    "<<<CASE\nA fictional retailer uses a model to sort incoming customer emails into "
    "billing, delivery and returns queues. Staff read every email.\nCASE>>>"
)


class RegistryError(Exception):
    """The model registry is malformed or does not list the requested model."""


class BakeoffError(Exception):
    """The bake-off cannot run as asked; the message says why."""


class BuildCheckError(Exception):
    """A downloaded model build fails the supply-chain checks (ADR-008)."""


@dataclass(frozen=True)
class ModelEntry:
    slug: str
    repo: str
    revision: str
    weights: dict = field(default_factory=dict)
    template: dict = field(default_factory=dict)
    local_build: str | None = None  # converted here from `repo` at `revision`
    stop_tokens: tuple[str, ...] = ()  # end-of-turn tokens a build's config forgot
    card_mismatch: str | None = None  # how the build differs from its model card (BO-4)


class Registry(dict):
    """Model entries keyed by slug, remembering which file they came from."""

    def __init__(self, path: Path):
        super().__init__()
        self.path = path

    def get_entry(self, slug: str) -> ModelEntry:
        if slug not in self:
            raise RegistryError(
                f"{self.path}: model {slug!r} is not in the registry ({', '.join(self)})"
            )
        return self[slug]


def load_registry(path: Path = REGISTRY_PATH) -> Registry:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise RegistryError(f"{path}: cannot read ({exc})") from exc
    registry = Registry(path)
    for slug, values in data.get("models", {}).items():
        registry[slug] = _entry_from_toml(path, slug, values)
    return registry


def _entry_from_toml(path: Path, slug: str, values: dict) -> ModelEntry:
    if not SLUG_PATTERN.match(slug):
        raise RegistryError(
            f"{path}: model key {slug!r} must match {SLUG_PATTERN.pattern}"
        )
    missing = [key for key in REQUIRED_KEYS if not values.get(key)]
    if missing:
        raise RegistryError(f"{path}: model {slug} is missing {', '.join(missing)}")
    for key in ("weights", "template"):
        if not isinstance(values[key], dict):
            raise RegistryError(f"{path}: model {slug} {key} must be a table")
    reserved = sorted(set(values["template"]) & set(RESERVED_TEMPLATE_KEYS))
    if reserved:
        raise RegistryError(
            f"{path}: model {slug} template may not set {', '.join(reserved)}"
        )
    if not REVISION_PATTERN.match(str(values["revision"])):
        raise RegistryError(
            f"{path}: model {slug} revision must be a full 40-character commit hash"
        )
    local = values.get("local_build")
    if local is not None and not (
        isinstance(local, str) and SLUG_PATTERN.fullmatch(local) and local.strip(".")
    ):
        raise RegistryError(
            f"{path}: model {slug} local_build must be a folder name matching {SLUG_PATTERN.pattern}"
        )
    stops = values.get("stop_tokens", [])
    if not (isinstance(stops, list) and all(isinstance(t, str) and t for t in stops)):
        raise RegistryError(
            f"{path}: model {slug} stop_tokens must be a list of token strings"
        )
    mismatch = values.get("card_mismatch")
    if mismatch is not None and not (isinstance(mismatch, str) and mismatch.strip()):
        raise RegistryError(
            f"{path}: model {slug} card_mismatch must be text saying what differs"
        )
    bad = [
        name
        for name, h in values["weights"].items()
        if not SHA256_PATTERN.match(str(h))
    ]
    if bad:
        raise RegistryError(
            f"{path}: model {slug} weights hash for {', '.join(bad)} is not 64 hex characters"
        )
    return ModelEntry(
        slug=slug,
        repo=values["repo"],
        revision=values["revision"],
        weights=dict(values["weights"]),
        template=dict(values["template"]),
        local_build=local,
        stop_tokens=tuple(stops),
        card_mismatch=mismatch,
    )


def snapshot_files(root: Path) -> list[str]:
    """Every file in a downloaded build, including subfolders, as relative paths."""
    return sorted(
        p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()
    )


def check_build_files(names: list[str]) -> None:
    """Safetensors weights only; no code or pickle files anywhere in the build (ADR-008)."""
    bad = [n for n in names if n.lower().endswith(FORBIDDEN_SUFFIXES)]
    if bad:
        raise BuildCheckError(f"build contains code or pickle files: {', '.join(bad)}")
    if not any(n.endswith(".safetensors") for n in names):
        raise BuildCheckError("build has no .safetensors weights")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_weights(root: Path, registered: dict[str, str]) -> None:
    """Every weights file must be registered, and every registered hash must match."""
    present = {n for n in snapshot_files(root) if n.endswith(".safetensors")}
    unregistered = sorted(present - set(registered))
    absent = sorted(set(registered) - present)
    if unregistered or absent:
        raise BuildCheckError(
            "weights files differ from the registry: "
            f"unregistered {unregistered or 'none'}, missing {absent or 'none'}"
        )
    for name in sorted(present):
        if _sha256(root / name) != registered[name]:
            raise BuildCheckError(f"{name}: hash differs from the registry")


class Generator(Protocol):
    def load(self) -> None: ...
    def generate(self, prompt: str) -> str: ...
    def peak_memory_gb(self) -> float: ...


class MlxGenerator:
    """A pinned, checked MLX model: greedy, thinking off, one user message."""

    def __init__(self, entry: ModelEntry, adapter_path: str | None = None):
        self.entry = entry
        self.adapter_path = adapter_path
        self.template = entry.template
        self.model = None
        self.tokenizer = None

    def load(self) -> None:
        import mlx.core as mx
        from mlx_lm import load

        mx.reset_peak_memory()
        if self.entry.local_build:
            path = LOCAL_BUILD_DIR / self.entry.local_build
            if not path.is_dir():
                raise BuildCheckError(
                    f"local build {self.entry.local_build} not found in {LOCAL_BUILD_DIR}; "
                    "convert it first (see data/models.toml converted_with)"
                )
        else:
            path = self._download()
        check_build_files(snapshot_files(path))
        verify_weights(path, self.entry.weights)
        self.model, self.tokenizer = load(
            str(path), adapter_path=self.adapter_path, trust_remote_code=False
        )
        for token in self.entry.stop_tokens:
            token_id = self.tokenizer.convert_tokens_to_ids(token)
            if (
                token_id is None
                or self.tokenizer.convert_ids_to_tokens(token_id) != token
            ):
                raise BuildCheckError(
                    f"stop token {token!r} is not in the tokenizer's vocabulary"
                )
            self.tokenizer.add_eos_token(token)

    def _download(self) -> Path:
        from huggingface_hub import snapshot_download

        try:  # use the cached pinned revision first; fetch only if it is missing
            path = Path(
                snapshot_download(
                    self.entry.repo, revision=self.entry.revision, local_files_only=True
                )
            )
        except Exception:  # noqa: BLE001 - any cache miss falls back to a pinned download
            path = Path(
                snapshot_download(self.entry.repo, revision=self.entry.revision)
            )
        return path

    def render(self, prompt: str) -> str:
        return render_chat(self.tokenizer, prompt, self.template)

    def generate(self, prompt: str) -> str:
        from mlx_lm import generate
        from mlx_lm.sample_utils import make_sampler

        return generate(
            self.model,
            self.tokenizer,
            self.render(prompt),
            max_tokens=MAX_TOKENS,
            sampler=make_sampler(temp=0.0),
        )

    def peak_memory_gb(self) -> float:
        import mlx.core as mx

        return mx.get_peak_memory() / 1e9


def _printable(text: str, limit: int = 600) -> str:
    """Untrusted text (model output, library errors): drop control characters before printing."""
    cleaned = "".join(c for c in text if c in "\n\t" or c.isprintable())
    return cleaned[:limit] + ("…" if len(cleaned) > limit else "")


@dataclass
class ChildOutcome:
    ok: bool
    result: dict = field(default_factory=dict)
    reason: str = ""


def run_child(
    command: list[str], on_wait: Callable[[], None] | None = None
) -> ChildOutcome:
    """Run a model in a child process; turn every ending into a recorded outcome.

    `on_wait` is called every few seconds while the child works (progress display).
    """
    proc = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        cwd=ROOT,
    )
    try:
        while True:
            try:
                stdout, stderr = proc.communicate(timeout=POLL_SECONDS)
                break
            except subprocess.TimeoutExpired:
                if on_wait is not None:
                    on_wait()
    except BaseException:  # Ctrl-C or a progress error: never leave the model running
        proc.kill()
        proc.wait()
        raise
    return outcome_from(proc.returncode, stdout, stderr)


def outcome_from(returncode: int, stdout: str, stderr: str) -> ChildOutcome:
    """Turn a child's exit status and output into a recorded outcome."""
    last_line = stdout.strip().splitlines()[-1] if stdout.strip() else ""
    try:
        result = json.loads(last_line) if last_line else {}
    except json.JSONDecodeError:
        result = {}
    if not isinstance(result, dict):
        result = {}
    if returncode == 0:
        if all(key in result for key in RESULT_KEYS):
            return ChildOutcome(ok=True, result=result)
        return ChildOutcome(
            ok=False, reason="the model process finished but printed no result"
        )
    if returncode < 0:
        signal_number = -returncode
        cause = " (SIGKILL, likely out of memory)" if signal_number == 9 else ""
        return ChildOutcome(ok=False, reason=f"killed by signal {signal_number}{cause}")
    if returncode == OVER_MEMORY_EXIT:
        peak = result.get("peak_memory_gb", "unknown")
        return ChildOutcome(
            ok=False,
            result=result,
            reason=f"peak memory {peak} GB above the {MEMORY_LIMIT_GB} GB limit",
        )
    tail = stderr.strip().splitlines()[-1] if stderr.strip() else "no message"
    return ChildOutcome(
        ok=False,
        reason=f"exited with status {returncode}: {_printable(_scrub(tail), 300)}",
    )


def _child_smoke(slug: str) -> int:
    """Child side: load, answer one case, print one JSON line."""
    generator = MlxGenerator(load_registry().get_entry(slug))
    start = time.perf_counter()
    generator.load()
    loaded = time.perf_counter()
    raw = generator.generate(SMOKE_PROMPT)
    done = time.perf_counter()
    peak = round(generator.peak_memory_gb(), 2)
    result = {
        "load_seconds": round(loaded - start, 2),
        "answer_seconds": round(done - loaded, 2),
        "peak_memory_gb": peak,
        "raw": raw,
    }
    print(json.dumps(result))
    return OVER_MEMORY_EXIT if peak > MEMORY_LIMIT_GB else 0


def smoke(slug: str) -> int:
    load_registry().get_entry(
        slug
    )  # fail fast on an unknown slug, before the child starts
    outcome = run_child(
        [sys.executable, "-m", "lab.bakeoff", "_child-smoke", "--model", slug]
    )
    if not outcome.ok:
        print(f"Smoke test for {slug}: EXCLUDED — {outcome.reason}")
        return 1
    result = outcome.result
    _, status = parse_answer(result.get("raw"))
    print(f"Model: {slug}")
    print(
        f"Load seconds: {result['load_seconds']} (checks, hash and loading the weights)"
    )
    print(
        f"Answer seconds: {result['answer_seconds']} (one answer, up to {MAX_TOKENS} tokens)"
    )
    print(f"Peak memory: {result['peak_memory_gb']} GB (limit {MEMORY_LIMIT_GB} GB)")
    print(f"Answer readable as a record: {'yes' if status == 'ok' else 'no'}")
    print("Answer:")
    print(_printable(result.get("raw") or "", limit=8000))
    return 0


# ---------- the bake-off run (P4-C02; BO-2, BO-4, BO-7) ----------


@dataclass
class Exam:
    """The pinned prompt and gold cases every candidate is given (BO-2)."""

    prompt_text: str
    prompt_file: str
    prompt_version: str
    prompt_sha256: str
    guideline_version: str
    gold_file: str
    gold_version: str
    gold_sha256: str
    cases: list[tuple[str, str]]  # (id, description), in gold-file order


def _shown(path: Path) -> str:
    """A path for the record: relative to the repository when it is inside it."""
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return path.name


def load_exam(
    prompt_path: Path = BAKEOFF_PROMPT, gold_path: Path = BAKEOFF_GOLD
) -> Exam:
    """Read and check the prompt and gold set before any model is loaded."""
    prompt_path, gold_path = Path(prompt_path), Path(gold_path)
    version = re.fullmatch(r"zero-shot-(v\d+)\.txt", prompt_path.name)
    if not version:
        raise BakeoffError(f"{prompt_path.name}: not a zero-shot-v<N>.txt prompt file")
    try:
        prompt_bytes = prompt_path.read_bytes()
        prompt_text = prompt_bytes.decode("utf-8")
        gold_bytes = gold_path.read_bytes()
    except (OSError, UnicodeDecodeError) as exc:
        raise BakeoffError(f"cannot read the prompt or gold file ({exc})") from exc
    prompt_sha = hashlib.sha256(prompt_bytes).hexdigest()
    if (
        prompt_path.resolve() == BAKEOFF_PROMPT.resolve()
        and prompt_sha != BAKEOFF_PROMPT_SHA256
    ):
        raise BakeoffError(
            f"{prompt_path.name} differs from the pinned bake-off prompt; every candidate "
            "must get the same prompt"
        )
    meta_path = gold_path.with_name(
        gold_path.name.removesuffix(".jsonl") + ".meta.json"
    )
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BakeoffError(f"{meta_path.name}: cannot read the gold meta file") from exc
    gold_sha = hashlib.sha256(gold_bytes).hexdigest()
    if gold_sha != meta.get("sha256"):
        raise BakeoffError(
            f"{gold_path.name}: hash differs from {meta_path.name}; the gold set was changed"
        )
    for key in ("sha256", "guideline_version", "gold_version"):
        if not meta.get(key):
            raise BakeoffError(f"{meta_path.name}: the meta file needs {key}")
    stamp = _stamp(prompt_text)
    if stamp != meta.get("guideline_version"):
        raise BakeoffError(
            f"{prompt_path.name} is from guideline {stamp} but the gold set uses guideline "
            f"{meta.get('guideline_version')}"
        )
    cases: list[tuple[str, str]] = []
    seen: set[str] = set()
    for number, line in enumerate(gold_bytes.decode("utf-8").split("\n"), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise BakeoffError(
                f"{gold_path.name}: line {number} is not valid JSON"
            ) from exc
        if not isinstance(row, dict):
            raise BakeoffError(f"{gold_path.name}: line {number} is not a JSON object")
        case_id, description = row.get("id"), row.get("description")
        if not isinstance(case_id, str) or case_id in seen:
            raise BakeoffError(
                f"{gold_path.name}: line {number}: missing or duplicate id"
            )
        if problems := description_problems(description):
            raise BakeoffError(
                f"{gold_path.name}: case {case_id}: {'; '.join(problems)}"
            )
        seen.add(case_id)
        cases.append((case_id, description))
    if seal.is_sealed(cases):
        raise BakeoffError(
            f"{gold_path.name} is sealed (it holds test-set cases); a sealed file is scored "
            "only with --final, which arrives in P8-C01"
        )
    fill(prompt_text, cases[0][1])  # the prompt has exactly one case placeholder
    return Exam(
        prompt_text=prompt_text,
        prompt_file=_shown(prompt_path),
        prompt_version=version.group(1),
        prompt_sha256=prompt_sha,
        guideline_version=stamp,
        gold_file=_shown(gold_path),
        gold_version=meta["gold_version"],
        gold_sha256=gold_sha,
        cases=cases,
    )


def answer_cases(
    generator: Generator, exam: Exam, out_dir: Path, limit: int | None
) -> tuple[int, dict]:
    """Child side: load, answer each case, append each answer to disk as it comes.

    Returns (exit status, result); the status is OVER_MEMORY_EXIT above the limit.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    generator.load()
    result = {
        "load_seconds": round(time.perf_counter() - start, 2),
        "answer_seconds": None,
        "peak_memory_gb": round(generator.peak_memory_gb(), 2),
        "cases_answered": 0,
    }
    _write_json(out_dir / "loaded.json", dict(result))  # survives a kill in case 1
    if result["peak_memory_gb"] > MEMORY_LIMIT_GB:
        return OVER_MEMORY_EXIT, result
    seconds: list[float] = []
    with (out_dir / "outputs.jsonl").open("a", encoding="utf-8") as outputs:
        for case_id, description in exam.cases[:limit]:
            began = time.perf_counter()
            raw = generator.generate(fill(exam.prompt_text, description))
            seconds.append(round(time.perf_counter() - began, 2))
            peak = round(generator.peak_memory_gb(), 2)
            row = {
                "id": case_id,
                "raw": raw,
                "seconds": seconds[-1],
                "peak_memory_gb": peak,
            }
            outputs.write(json.dumps(row, ensure_ascii=False) + "\n")
            outputs.flush()
            os.fsync(
                outputs.fileno()
            )  # an out-of-memory kill keeps every answer so far
            result.update(
                peak_memory_gb=max(result["peak_memory_gb"], peak),
                cases_answered=len(seconds),
                answer_seconds=round(sum(seconds) / len(seconds), 2),
            )
            if peak > MEMORY_LIMIT_GB:
                return OVER_MEMORY_EXIT, result
    return 0, result


def _child_run(args: argparse.Namespace) -> int:
    entry = load_registry(Path(args.registry)).get_entry(args.model)
    exam = load_exam(Path(args.prompt), Path(args.gold))
    generator = MlxGenerator(entry, adapter_path=args.adapter)
    code, result = answer_cases(generator, exam, Path(args.out), args.limit)
    print(json.dumps(result))
    return code


def _read_rows(path: Path) -> list[dict]:
    """Answers written so far; a line torn by a kill is left out.

    Lines are split on newline bytes only: model text may hold U+2028 or other
    characters that str.splitlines() would treat as line breaks.
    """
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return []
    rows = []
    for line in data.split(b"\n"):
        if not line.strip():
            continue
        try:
            row = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _write_json(path: Path, data: dict) -> None:
    partial = path.with_suffix(".partial")
    partial.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    os.replace(partial, path)


def _mlx_lm_version() -> str:
    try:
        return importlib.metadata.version("mlx-lm")
    except importlib.metadata.PackageNotFoundError:
        return "(not installed)"


def _scrub(text: str) -> str:
    """Keep local folder names (and so the user name) out of committed records."""
    return text.replace(str(ROOT), ".").replace(str(Path.home()), "~")


def _exclude(out: Path, record: dict, reason: str, peak, answered: int, echo) -> int:
    reason = _scrub(reason)
    shown_peak = f"{peak} GB" if peak is not None else "not recorded"
    record.update(
        status="excluded", reason=reason, cases_answered=answered, peak_memory_gb=peak
    )
    _write_json(out / "run.json", record)
    (out / "excluded.md").write_text(
        f"# {record['model']}: excluded from the bake-off\n\n"
        f"- Reason: {reason}\n"
        f"- Last recorded peak memory: {shown_peak} (limit {MEMORY_LIMIT_GB} GB)\n"
        f"- Cases answered before stopping: {answered} of {record['cases_planned']}\n"
        f"- Run date: {record['run_date']}\n\n"
        "Answers recorded before stopping stay in outputs.jsonl and are not scored.\n"
        "If the cause is not the model (a missing file, a network error), fix it and run\n"
        "again with --replace.\n",
        encoding="utf-8",
    )
    echo(f"{record['model']}: EXCLUDED — {reason}")
    echo(f"Cases answered before stopping: {answered} of {record['cases_planned']}")
    echo(f"Recorded in {_shown(out / 'excluded.md')}")
    echo("If the cause is not the model, fix it and run again with --replace.")
    return 1


def _inside(path: Path, folder: Path) -> bool:
    """Is `path` inside `folder`? Compares real files, so letter case cannot fool it."""
    if not folder.exists():  # macOS folders ignore letter case, so compare without it
        return Path(str(path.resolve()).casefold()).is_relative_to(
            Path(str(folder.resolve()).casefold())
        )
    for candidate in (path, *path.parents):
        if candidate.exists() and os.path.samefile(candidate, folder):
            return True
    return False


def adapter_sha256(folder: Path) -> str:
    """A saved copy's fingerprint: sha256 of the weights bytes, then the config bytes."""
    digest = hashlib.sha256((Path(folder) / ADAPTER_FILE).read_bytes())
    digest.update((Path(folder) / CONFIG_FILE).read_bytes())
    return digest.hexdigest()


def _check_adapter(folder: Path) -> Path:
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise BakeoffError(f"--adapter {_shown(folder)}: not a folder")
    for name in (ADAPTER_FILE, CONFIG_FILE):
        if not (folder / name).is_file():
            raise BakeoffError(
                f"--adapter {_shown(folder)}: a step folder needs {name} (specs-002 ADR-013)"
            )
    return folder


def _stale_files(out: Path) -> list[Path]:
    return sorted({p for pattern in STALE_PATTERNS for p in out.glob(pattern)})


def run(
    slug: str,
    out: Path | None = None,
    limit: int | None = None,
    replace: bool = False,
    registry_path: Path = REGISTRY_PATH,
    prompt_path: Path = BAKEOFF_PROMPT,
    gold_path: Path = BAKEOFF_GOLD,
    child: Callable[[list[str]], ChildOutcome] | None = None,
    echo: Callable[[str], None] = print,
    adapter: Path | None = None,
) -> int:
    """Give one candidate the bake-off exam in a child process; record the result."""
    entry = load_registry(registry_path).get_entry(slug)
    exam = load_exam(prompt_path, gold_path)
    total = len(exam.cases)
    if limit is not None and not 1 <= limit <= total:
        raise BakeoffError(f"--limit must be between 1 and {total}")
    if out is None and (
        adapter is not None or Path(gold_path).resolve() != BAKEOFF_GOLD.resolve()
    ):
        raise BakeoffError(
            "scoring a saved copy or another case file needs its own folder: add --out "
            "<folder>, so it can never replace the bake-off run in results/bakeoff"
        )
    if limit is not None and out is None:
        raise BakeoffError(
            "a trial with --limit needs its own folder: add --out <folder>, so it can "
            "never replace a full run in results/bakeoff"
        )
    out = (Path(out) if out else RESULTS_DIR / slug).resolve()
    if limit is not None and _inside(out, RESULTS_DIR):
        raise BakeoffError(
            "a trial with --limit must be written outside results/bakeoff"
        )
    if limit is not None and _inside(out, ROOT) and not _inside(out, WORK_DIR):
        raise BakeoffError(
            "a trial with --limit inside the repository must be written under work/, "
            "which is never committed"
        )
    if any(_inside(out, folder) for folder in EVIDENCE_DIRS) and (
        adapter is not None or Path(gold_path).resolve() != BAKEOFF_GOLD.resolve()
    ):
        raise BakeoffError(
            "a saved copy or another case file is never scored into results/bakeoff or "
            "results/bakeoff-repeat, which hold the bake-off evidence; choose another "
            "--out folder"
        )
    if adapter is not None:
        adapter = _check_adapter(adapter)
    fingerprint = adapter_sha256(adapter) if adapter is not None else None
    planned = limit or total
    existing = _stale_files(out) if out.is_dir() else []
    if existing and replace:
        earlier = _read_json(out / "run.json")
        if earlier is None:
            raise BakeoffError(
                f"{_shown(out)} has no readable run.json, so it does not look like a run "
                "folder; --replace will not delete its files"
            )
        if earlier.get("model") != slug:
            raise BakeoffError(
                f"{_shown(out)} holds a run of {earlier.get('model')}, not {slug}; "
                "--replace will not delete it"
            )
    if existing and not replace:
        raise BakeoffError(
            f"{_shown(out)} already holds a run ({', '.join(p.name for p in existing)}); "
            "add --replace to delete it and start again"
        )
    out.mkdir(parents=True, exist_ok=True)
    for path in existing:
        if path.name != "run.json":  # replaced in one step below, never left missing
            path.unlink()
    for name in OWN_TEMPORARIES:  # half-written by an interrupted earlier run
        (out / name).unlink(missing_ok=True)
    record = {
        "model": slug,
        "repo": entry.repo,
        "build_revision": entry.revision,
        "local_build": entry.local_build,
        "weights_sha256": entry.weights,
        "adapter": _shown(adapter) if adapter is not None else None,
        "adapter_sha256": fingerprint,
        "prompt_file": exam.prompt_file,
        "prompt_version": exam.prompt_version,
        "prompt_sha256": exam.prompt_sha256,
        "guideline_version": exam.guideline_version,
        "gold_file": exam.gold_file,
        "gold_version": exam.gold_version,
        "gold_sha256": exam.gold_sha256,
        "settings": {
            "temperature": 0.0,
            "max_tokens": MAX_TOKENS,
            "template": entry.template,
            "stop_tokens": list(entry.stop_tokens),
        },
        "mlx_lm_version": _mlx_lm_version(),
        "run_date": datetime.date.today().isoformat(),
        "memory_limit_gb": MEMORY_LIMIT_GB,
        "cases_planned": planned,
        "cases_answered": 0,
        "status": "running",
    }
    if entry.card_mismatch:
        reason = (
            f"the build differs from its model card ({entry.card_mismatch}); "
            "not used until resolved"
        )
        return _exclude(out, record, reason, None, 0, echo)
    _write_json(out / "run.json", record)
    outputs = out / "outputs.jsonl"
    command = [
        sys.executable, "-m", "lab.bakeoff", "_child-run",
        "--model", slug, "--out", str(out), "--registry", str(registry_path),
        "--prompt", str(prompt_path), "--gold", str(gold_path),
    ]  # fmt: skip
    if limit is not None:
        command += ["--limit", str(limit)]
    if adapter is not None:
        command += ["--adapter", str(adapter)]
    echo(
        f"Running {slug} on {planned} cases (prompt {exam.prompt_version}, gold {exam.gold_version})."
    )
    shown = [0]

    def progress() -> None:
        answered = len(_read_rows(outputs))
        if answered != shown[0]:
            shown[0] = answered
            echo(f"  {answered} of {planned} cases answered")

    try:
        outcome = (child or (lambda c: run_child(c, on_wait=progress)))(command)
    except KeyboardInterrupt:
        record.update(status="interrupted", cases_answered=len(_read_rows(outputs)))
        _write_json(out / "run.json", record)
        echo(
            "Stopped. The answers so far are kept but not scored; run again with --replace."
        )
        return 130
    except BaseException:
        record.update(status="failed", cases_answered=len(_read_rows(outputs)))
        _write_json(out / "run.json", record)
        raise
    rows = _read_rows(outputs)
    answered = len(rows)
    peak = outcome.result.get("peak_memory_gb")
    if peak is None and rows:
        peak = rows[-1].get("peak_memory_gb")
    if peak is None:
        loaded = _read_json(out / "loaded.json")
        peak = loaded.get("peak_memory_gb") if loaded else None
    if not outcome.ok:
        return _exclude(out, record, outcome.reason, peak, answered, echo)
    if adapter is not None and (
        not all((adapter / n).is_file() for n in (ADAPTER_FILE, CONFIG_FILE))
        or adapter_sha256(adapter) != fingerprint
    ):
        reason = "the adapter copy changed during scoring, so its answers are not tied to one copy"
        return _exclude(out, record, reason, peak, answered, echo)
    if [row.get("id") for row in rows] != [
        case_id for case_id, _ in exam.cases[:planned]
    ]:
        reason = (
            f"the model process finished but recorded {answered} of {planned} answers"
        )
        return _exclude(out, record, reason, peak, answered, echo)
    record.update(
        status="complete" if planned == total else "partial",
        cases_answered=answered,
        load_seconds=outcome.result["load_seconds"],
        mean_seconds_per_case=outcome.result["answer_seconds"],
        peak_memory_gb=peak,
    )
    _write_json(out / "run.json", record)
    (out / "loaded.json").unlink(missing_ok=True)  # its numbers are now in run.json
    echo(f"{answered} of {planned} cases answered ({record['status']}).")
    echo(f"Load seconds: {record['load_seconds']}")
    echo(f"Mean seconds per case: {record['mean_seconds_per_case']}")
    echo(f"Peak memory: {peak} GB (limit {MEMORY_LIMIT_GB} GB)")
    echo(f"Saved: {_shown(outputs)} and run.json")
    return 0


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


# What must match for two runs to count as a repeat of the same conditions (BO-7).
REPEAT_KEYS = (
    "model", "build_revision", "local_build", "prompt_sha256", "gold_sha256",
    "weights_sha256", "adapter_sha256", "settings", "mlx_lm_version", "cases_planned",
    "status",
)  # fmt: skip


def _finished_run(folder: Path) -> tuple[dict, dict[str, str]]:
    folder = Path(folder)
    record = _read_json(folder / "run.json")
    if record is None:
        raise BakeoffError(f"{folder}: no readable run.json")
    if record.get("status") not in ("complete", "partial"):
        raise BakeoffError(
            f"{folder}: run status is {record.get('status')}; only finished runs can be compared"
        )
    rows = _read_rows(folder / "outputs.jsonl")
    ids = [row.get("id") for row in rows]
    if len(set(ids)) != len(ids):
        raise BakeoffError(f"{folder}: outputs.jsonl has a duplicate case id")
    if len(rows) != record.get("cases_planned"):
        raise BakeoffError(
            f"{folder}: {len(rows)} readable answers for {record.get('cases_planned')} cases"
        )
    labels = {}
    for row in rows:
        parsed, status = parse_answer(row.get("raw"))
        labels[row["id"]] = parsed.tier if parsed else status
    return record, labels


def compare_runs(first: Path, second: Path) -> tuple[int, int, list[str], bool]:
    """(identical labels, cases, differing ids, full exam?) for a repeat run (BO-7)."""
    if (
        Path(first).exists()
        and Path(second).exists()
        and os.path.samefile(first, second)
    ):
        raise BakeoffError("a repeat needs two different run folders")
    (run_a, a), (run_b, b) = _finished_run(first), _finished_run(second)
    different = [key for key in REPEAT_KEYS if run_a.get(key) != run_b.get(key)]
    if different:
        raise BakeoffError(
            f"the runs were not made under the same conditions: {', '.join(different)} differ"
        )
    if set(a) != set(b):
        only = sorted(set(a) ^ set(b))
        raise BakeoffError(f"the runs cover different cases: {', '.join(only)}")
    differing = sorted(case_id for case_id in a if a[case_id] != b[case_id])
    return len(a) - len(differing), len(a), differing, run_a["status"] == "complete"


def _stop_on_hangup_or_term() -> None:
    """Treat a closed terminal or a kill request like Ctrl-C, so the model stops too."""

    def stop(signum, frame):
        raise KeyboardInterrupt

    for sig in (signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(sig) is not signal.SIG_IGN:  # respect nohup
            signal.signal(sig, stop)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run candidate models on this Mac.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("smoke", "_child-smoke"):
        sub.add_parser(name).add_argument("--model", required=True)
    run_parser = sub.add_parser("run", help="give one candidate the bake-off exam")
    run_parser.add_argument("--model", required=True)
    run_parser.add_argument(
        "--limit", type=int, help="only the first N cases (a trial)"
    )
    run_parser.add_argument(
        "--out", type=Path, help="run folder (default results/bakeoff/<slug>)"
    )
    run_parser.add_argument(
        "--replace", action="store_true", help="delete an earlier run first"
    )
    run_parser.add_argument(
        "--adapter", type=Path, help="a saved copy's step folder (default: untrained)"
    )
    run_parser.add_argument(
        "--gold", type=Path, default=BAKEOFF_GOLD, help="case file (default gold-v2)"
    )
    child = sub.add_parser("_child-run")
    for flag in ("--model", "--out", "--registry", "--prompt", "--gold"):
        child.add_argument(flag, required=True)
    child.add_argument("--limit", type=int)
    child.add_argument("--adapter")
    pair = sub.add_parser("compare-runs", help="are two runs' labels identical? (BO-7)")
    pair.add_argument("first", type=Path)
    pair.add_argument("second", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "_child-smoke":
            return _child_smoke(args.model)
        if args.command == "_child-run":
            return _child_run(args)
        if args.command == "run":
            _stop_on_hangup_or_term()
            return run(
                args.model, out=args.out, limit=args.limit, replace=args.replace,
                gold_path=args.gold, adapter=args.adapter,
            )  # fmt: skip
        if args.command == "compare-runs":
            same, total, differing, full = compare_runs(args.first, args.second)
            print(f"{same} of {total} identical labels")
            if not full:
                print("(trial runs, not the full exam)")
            if differing:
                print(f"Differing: {', '.join(differing)}")
            return 0 if not differing else 1
        return smoke(args.model)
    except (RegistryError, BuildCheckError, BakeoffError, OSError) as exc:
        print(f"bakeoff: {_printable(_scrub(str(exc)), 300)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
