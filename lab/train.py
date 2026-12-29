"""Training commands: the memory test and the tracer (specs-002 ADR-021, ADR-023, ADR-013).

    python -m lab.train memory-test --lines fixture   10 steps on the 10 longest lines
    python -m lab.train tracer --steps 20 --save-every 10
    python -m lab.train early-look --batches 1        two passes over batch 1 (D-S2-28)

Both run `lab.trainchild` as a child process, kept awake with `caffeinate`. While it
runs, the parent:
- reads the child's JSON lines and writes `loss.csv`;
- reads the child's physical footprint (the macOS figure that includes GPU memory)
  about once a second, and stops the child above 6.5 GB (the memory guard);
- after each save, builds a step folder `step-SSSS/` holding `adapters.safetensors`
  and `adapter_config.json`, and records its fingerprint (`adapter_sha256`).

The memory test refuses to start without a notebook entry whose header names it
(`memory-test: NN`) and carries the owner's prediction. The tracer is a practice run
in `work/`: it is never counted and needs no prediction. The early look (P6-C10)
trains on accepted batches 1 to N and refuses without the owner's prediction. Training
runs (`train run`) and scoring saved copies (`train score`) arrive in P7-C01.
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from lab import examples
from lab.bakeoff import (
    ADAPTER_FILE,
    BAKEOFF_PROMPT,
    BAKEOFF_PROMPT_SHA256,
    CONFIG_FILE,
    REGISTRY_PATH,
    _mlx_lm_version,
    _scrub,
    _stop_on_hangup_or_term,
    _write_json,
    adapter_sha256,
    load_registry,
)
from lab.spotcheck import load_state

ROOT = Path(__file__).resolve().parent.parent
MODEL = "qwen3.5-0.8b"
LIMIT_GB = 6.5  # R2-TR-1
FIXTURE_EXAMPLES = ROOT / "tests" / "fixtures" / "training" / "fixture-examples.jsonl"
FIXTURE_VALID = {"FX-11", "FX-12"}
CHILD = [sys.executable, "-m", "lab.trainchild"]
LOSS_COLUMNS = ("step", "train_loss", "val_loss", "peak_memory_gb", "seconds")
# Cross-cutting ADR-010 (owner D-S2-17 to D-S2-19, D-S2-22) and ADR-023.
SETTINGS = {
    "method": "lora",
    "rank": 8,
    "scale": 20.0,
    "dropout": 0.0,
    "layers": 6,
    "learning_rate": 1e-4,
    "batch_size": 1,
    "seed": 2612,
    "max_tokens": 5376,
    "prompt_masking": True,
    "frozen_prefix": True,
    "gradient_checkpointing": False,
    "cache_limit_gb": 0.25,
    "loop": "lab.trainchild",  # our own step loop, not mlx-lm's train() (FN-003)
}
MEMORY_TEST_STEPS = 10


class TrainError(Exception):
    """A training command that cannot start or cannot continue."""


@dataclass(frozen=True)
class Paths:
    """Where the commands read and write; tests point it at a scratch folder."""

    root: Path

    @property
    def notebook(self) -> Path:
        return self.root / "notebook"

    @property
    def results(self) -> Path:
        return self.root / "results" / "training"

    @property
    def work(self) -> Path:
        return self.root / "work"

    def shown(self, path: Path) -> str:
        """A repository-relative path for committed records."""
        try:
            return str(Path(path).resolve().relative_to(self.root.resolve()))
        except ValueError:
            return Path(path).name


# ---------- the notebook header (cross-cutting "Notebook header") ----------


def read_header(path: Path) -> dict:
    """{kind, number, change, prediction} from a notebook entry's fixed header."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    head = [line.strip() for line in lines if line.strip()][:1]
    match = (
        re.fullmatch(r"(run|memory-test|early-look):\s*(\d+)(?:\s+p(\d+))?", head[0])
        if head
        else None
    )
    if not match:
        return {}
    change = next(
        (l.split(":", 1)[1].strip() for l in lines[1:4] if l.startswith("change:")),
        None,
    )
    prediction, inside = [], False
    for line in lines:
        if line.strip() == "## Prediction":
            inside = True
            continue
        if inside and line.startswith("## "):
            break
        if inside:
            prediction.append(line)
    return {
        "kind": match.group(1),
        "number": int(match.group(2)),
        "passes": int(match.group(3)) if match.group(3) else None,
        "change": change,
        "prediction": "\n".join(prediction).strip(),
    }


def notebook_entry(
    paths: Paths, kind: str, number: int, passes: int | None = None
) -> Path:
    """The entry whose header names this test or run and carries a prediction.

    `passes` is for an early look with other than two passes: its header ends in " pP".
    """
    label = {
        "memory-test": f"{kind}: {number:02d}",
        "early-look": f"{kind}: {number}" + (f" p{passes}" if passes else ""),
    }.get(kind, f"{kind}: {number:03d}")
    found = [
        p
        for p in sorted(paths.notebook.glob("*.md"))
        if (h := read_header(p))
        and h["kind"] == kind
        and h["number"] == number
        and h["passes"] == passes
    ]
    if not found:
        raise TrainError(
            f"no notebook entry starts with '{label}'. Write one in notebook/ with the "
            "fixed header and your prediction first (see notebook/README.md, section 'Memory tests and runs')"
        )
    if len(found) > 1:
        raise TrainError(
            f"two notebook entries claim '{label}': {', '.join(p.name for p in found)}"
        )
    if not read_header(found[0])["prediction"]:
        raise TrainError(
            f"{found[0].name}: the prediction under '## Prediction' is empty"
        )
    return found[0]


# ---------- the child process and the memory guard ----------


def physical_footprint_gb(pid: int) -> float | None:
    """The process's physical footprint (includes GPU memory), from proc_pid_rusage."""

    class RusageInfoV0(ctypes.Structure):
        _fields_ = [("ri_uuid", ctypes.c_uint8 * 16)] + [
            (name, ctypes.c_uint64)
            for name in (
                "ri_user_time", "ri_system_time", "ri_pkg_idle_wkups", "ri_interrupt_wkups",
                "ri_pageins", "ri_wired_size", "ri_resident_size", "ri_phys_footprint",
                "ri_proc_start_abstime", "ri_proc_exit_abstime",
            )
        ]  # fmt: skip

    try:
        libc = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    except OSError:
        return None
    info = RusageInfoV0()
    if libc.proc_pid_rusage(pid, 0, ctypes.byref(info)) != 0:
        return None
    return info.ri_phys_footprint / 1e9


@dataclass
class ChildResult:
    status: str  # complete, stopped-memory, stopped-owner, crashed
    stop_reason: str | None
    peak_footprint_gb: float | None  # None when the footprint could not be read


MEMORY_ERROR = re.compile(
    r"out of memory|insufficient memory|unable to allocate|attempting to allocate|MemoryError",
    re.IGNORECASE,
)


POLL_SECONDS = 0.25


def run_child(command: list[str], on_event, limit_gb: float) -> ChildResult:
    """Run the child, pass each JSON line to on_event, and stop it above limit_gb.

    Two figures are guarded: the physical footprint, read every POLL_SECONDS, and the
    peak mlx itself reports for each step. Each misses what the other sees: the
    footprint includes memory mlx keeps for reuse, and mlx's peak catches a spike
    shorter than the polling interval (P5-C01 tracer smoke).
    """
    proc = subprocess.Popen(
        command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    awake = None
    if shutil.which("caffeinate"):  # keep the Mac awake while this child lives
        awake = subprocess.Popen(["caffeinate", "-i", "-w", str(proc.pid)])
    state = {"peak": 0.0, "over": None, "readings": 0}
    stop = threading.Event()

    def watch() -> None:
        while not stop.is_set() and proc.poll() is None:
            gb = physical_footprint_gb(proc.pid)
            if gb is not None:
                state["readings"] += 1
                state["peak"] = max(state["peak"], gb)
                on_event({"event": "footprint", "gb": gb})
                if gb > limit_gb and state["over"] is None:
                    state["over"] = f"physical footprint {gb:.2f} GB"
                    proc.kill()
            stop.wait(POLL_SECONDS)

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    stderr: list[str] = []
    reader = threading.Thread(target=lambda: stderr.extend(proc.stderr), daemon=True)
    reader.start()
    error = None
    try:
        for line in proc.stdout:
            if state["over"] is not None:
                break  # stopped: lines still in the pipe are not recorded
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                if event.get("event") == "error":
                    error = str(event.get("message"))
                on_event(event)
                peak = event.get("peak_memory_gb")
                if (
                    isinstance(peak, (int, float))
                    and peak > limit_gb
                    and state["over"] is None
                ):
                    state["over"] = (
                        f"mlx peak {peak:.2f} GB at step {event.get('step')}"
                    )
                    proc.kill()
                    break
        proc.wait()
    except KeyboardInterrupt:
        proc.kill()
        proc.wait()
        return ChildResult(
            "stopped-owner", "stopped by the owner (Ctrl-C or a closed terminal)",
            round(state["peak"], 3) if state["readings"] else None,
        )  # fmt: skip
    except BaseException:
        proc.kill()  # never leave a child training with the guard off
        proc.wait()
        raise
    finally:
        stop.set()
        watcher.join(timeout=5)
        reader.join(timeout=5)
        if awake and awake.poll() is None:
            awake.terminate()
    peak = round(state["peak"], 3) if state["readings"] else None
    tail = _clean("".join(stderr))[-2000:]  # cleaned whole, then cut
    error = _clean(error) if error is not None else None
    if state["over"] is not None:
        return ChildResult(
            "stopped-memory",
            f"{state['over']} above the {limit_gb} GB limit",
            peak,
        )
    if proc.returncode == 0:
        return ChildResult("complete", None, peak)
    if proc.returncode == -9 or MEMORY_ERROR.search(f"{error or ''}\n{tail}"):
        return ChildResult(
            "stopped-memory", "killed by the system or out of memory", peak
        )
    return ChildResult(
        "crashed", error or tail.strip()[-500:] or f"exit {proc.returncode}", peak
    )


# ---------- step folders and fingerprints (ADR-013) ----------


def build_step_folder(adapter_dir: Path, flat_name: str, step: int) -> tuple[Path, str]:
    """adapters/step-SSSS/ with the renamed weights and a copy of the config."""
    folder = Path(adapter_dir) / f"step-{step:04d}"
    folder.mkdir(exist_ok=False)
    shutil.copyfile(Path(adapter_dir) / flat_name, folder / ADAPTER_FILE)
    shutil.copyfile(Path(adapter_dir) / CONFIG_FILE, folder / CONFIG_FILE)
    return folder, adapter_sha256(folder)


# ---------- one training job: lines, child, records ----------


def _clean(text: str) -> str:
    """Scrub a child's text before any cut, so no part of a local path survives."""
    return _scrub(text.replace(str(ROOT), "."))


def scrub(text: str | None, paths: Paths) -> str | None:
    """Keep local folder names (and so the user name) out of committed records."""
    if text is None:
        return None
    return _scrub(text.replace(str(paths.root), "."))


def _gb(value) -> str:
    return f"{value} GB" if value is not None else "not measured"


def fixture_lines(out_dir: Path) -> dict[str, str]:
    """Training lines from the twelve test-only fixture examples (10 train, 2 valid)."""
    data = BAKEOFF_PROMPT.read_bytes()
    if hashlib.sha256(data).hexdigest() != BAKEOFF_PROMPT_SHA256:
        raise TrainError(
            f"{BAKEOFF_PROMPT.name} differs from the pinned exam prompt; training lines must "
            "carry the exam's exact instructions"
        )
    prompt_text = data.decode("utf-8")
    hashes = examples.build_lines(
        examples.load_examples(FIXTURE_EXAMPLES), prompt_text, out_dir, FIXTURE_VALID
    )
    for name in ("train.jsonl", "valid.jsonl"):
        if problems := examples.check_lines(out_dir / name, prompt_text):
            raise TrainError("; ".join(problems))
    return hashes


@dataclass
class Job:
    folder: Path  # holds the lines, the child config, loss.csv and the adapters
    steps: int
    save_every: int
    val_every: int
    layers: int
    order: str  # "shuffle" or "longest-learning-first"


def train_job(
    job: Job, paths: Paths, child: list[str], echo, record: dict
) -> tuple[ChildResult, list[dict]]:
    """Run the child for one job; return its result and the per-step rows."""
    settings = {**SETTINGS, "layers": job.layers, "steps": job.steps}
    adapter_dir = job.folder / "adapters"
    config = {
        "model": MODEL,
        **{k: settings[k] for k in ("rank", "scale", "dropout", "layers", "learning_rate",
                                    "seed", "max_tokens", "cache_limit_gb")},
        "steps": job.steps,
        "save_every": job.save_every,
        "val_every": job.val_every,
        "order": job.order,
        "prompt_file": str(BAKEOFF_PROMPT),
        "train": str(job.folder / "train.jsonl"),
        "valid": str(job.folder / "valid.jsonl") if job.val_every else None,
        "adapter_dir": str(adapter_dir),
    }  # fmt: skip
    config_path = job.folder / "child-config.json"
    _write_json(config_path, config)
    record.update(
        settings=settings, status="running", copies=[], mlx_lm_version=_mlx_lm_version()
    )
    record_path = job.folder / "run.json"
    _write_json(record_path, record)
    rows: list[dict] = []
    footprint = {"since_step": None}
    loss_file = (job.folder / "loss.csv").open("w", newline="", encoding="utf-8")
    loss = csv.DictWriter(loss_file, fieldnames=LOSS_COLUMNS)
    loss.writeheader()
    started = time.perf_counter()

    def on_event(event: dict) -> None:
        kind = event.get("event")
        if kind == "footprint":
            footprint["since_step"] = max(footprint["since_step"] or 0.0, event["gb"])
        elif kind == "loaded":
            record["loaded"] = {k: v for k, v in event.items() if k != "event"}
            echo(
                f"Loaded: {event.get('train_lines')} training lines, instructions "
                f"{event.get('prefix_tokens')} tokens, longest learning part "
                f"{event.get('longest_learning_tokens')} tokens."
            )
        elif kind == "saved":
            folder, sha = build_step_folder(adapter_dir, event["file"], event["step"])
            record["copies"].append({"step": event["step"], "adapter_sha256": sha})
            _write_json(record_path, record)
            echo(f"  saved {paths.shown(folder)}")
        elif "step" in event and kind is None:
            since = footprint["since_step"]
            row = {
                **event,
                "footprint_gb": round(since, 3) if since is not None else None,
            }
            footprint["since_step"] = None
            rows.append(row)
            loss.writerow({c: event.get(c, "") for c in LOSS_COLUMNS})
            loss_file.flush()
            val = (
                f", validation loss {event['val_loss']}" if "val_loss" in event else ""
            )
            echo(
                f"  step {event['step']}: loss {event['train_loss']}{val}, "
                f"memory {_gb(row['footprint_gb'])}, {event.get('seconds')} s"
            )

    try:
        result = run_child([*child, "--config", str(config_path)], on_event, LIMIT_GB)
    except BaseException as exc:
        record.update(
            status="crashed", stop_reason=scrub(f"{type(exc).__name__}: {exc}", paths)
        )
        _write_json(record_path, record)
        raise
    finally:
        loss_file.close()
    record.update(
        status=result.status,
        stop_reason=scrub(result.stop_reason, paths),
        peak_memory_gb=result.peak_footprint_gb,
        minutes=round((time.perf_counter() - started) / 60, 2),
    )
    if result.status == "complete" and len(rows) != job.steps:
        record.update(
            status="crashed",
            stop_reason=f"the child reported {len(rows)} of {job.steps} steps",
        )
    result = ChildResult(
        record["status"], record["stop_reason"], result.peak_footprint_gb
    )
    _write_json(record_path, record)
    return result, rows


# ---------- the commands ----------


def next_memory_test(paths: Paths) -> int:
    numbers = [
        int(m.group(1))
        for p in paths.results.glob("memory-test-*.json")
        if (m := re.fullmatch(r"memory-test-(\d+)\.json", p.name))
    ]
    return max(numbers, default=0) + 1


def memory_test(lines: str, layers: int, paths: Paths, child: list[str], echo) -> int:
    if lines == "frozen":
        raise TrainError(
            "--lines frozen needs the frozen training set, which arrives in P6-C08; "
            "use --lines fixture until then"
        )
    number = next_memory_test(paths)
    entry = notebook_entry(paths, "memory-test", number)
    folder = paths.work / f"memory-test-{number:02d}"
    if folder.exists():
        shutil.rmtree(folder)  # scratch from an earlier, unrecorded attempt
    folder.mkdir(parents=True)
    hashes = fixture_lines(folder)
    echo(
        f"Memory test {number:02d}: {MEMORY_TEST_STEPS} steps, {layers} layers, limit {LIMIT_GB} GB."
    )
    record = {
        "memory_test": f"{number:02d}",
        "line_source": lines,
        "notebook": paths.shown(entry),
    }
    job = Job(
        folder,
        MEMORY_TEST_STEPS,
        MEMORY_TEST_STEPS,
        0,
        layers,
        "longest-learning-first",
    )
    result, rows = train_job(job, paths, child, echo, record)
    loaded = record.get("loaded", {})
    mlx_peaks = [
        r["peak_memory_gb"]
        for r in rows
        if isinstance(r.get("peak_memory_gb"), (int, float))
    ]
    peak_mlx = max(mlx_peaks) if mlx_peaks else None
    measured = result.peak_footprint_gb is not None and peak_mlx is not None
    passed = (
        result.status == "complete"
        and measured
        and result.peak_footprint_gb <= LIMIT_GB
        and peak_mlx <= LIMIT_GB
    )  # a memory test whose memory was never read does not pass
    summary = {
        "memory_test": f"{number:02d}",
        "date": datetime.date.today().isoformat(),
        "line_source": lines,
        "lines_sha256": hashlib.sha256(
            (folder / "train.jsonl").read_bytes()
            + (folder / "valid.jsonl").read_bytes()
        ).hexdigest(),
        "line_files_sha256": hashes,
        "tested_length": {
            "line_tokens": loaded.get("longest_line_tokens"),
            "learning_tokens": loaded.get("longest_learning_tokens"),
        },
        "settings": record["settings"],
        "base_model": MODEL,
        "base_revision": load_registry(REGISTRY_PATH).get_entry(MODEL).revision,
        "mlx_lm_version": record["mlx_lm_version"],
        "limit_gb": LIMIT_GB,
        "status": result.status,
        "stop_reason": result.stop_reason,
        "peak_footprint_gb": result.peak_footprint_gb,
        "peak_mlx_gb": peak_mlx,
        "steps": [
            {
                k: r.get(k)
                for k in (
                    "step",
                    "train_loss",
                    "peak_memory_gb",
                    "footprint_gb",
                    "seconds",
                    "learning_tokens",
                )
            }
            for r in rows
        ],
        "pass": passed,
        "notebook": paths.shown(entry),
    }
    paths.results.mkdir(parents=True, exist_ok=True)
    _write_json(paths.results / f"memory-test-{number:02d}.json", summary)
    verdict = "passed" if passed else "did not pass"
    seconds = [r["seconds"] for r in rows if r.get("seconds") is not None]
    mean = (
        f"{round(sum(seconds) / len(seconds), 2)} seconds"
        if seconds
        else "no measured seconds"
    )
    with entry.open("a", encoding="utf-8") as f:
        f.write(
            f"\n## Result (written by lab.train)\n\n"
            f"- Memory test {number:02d} {verdict}: {result.status}"
            f"{' (' + result.stop_reason + ')' if result.stop_reason else ''}.\n"
            f"- Peak physical footprint {_gb(result.peak_footprint_gb)} against the {LIMIT_GB} GB "
            f"limit; mlx's own peak {_gb(peak_mlx)}.\n"
            f"- {len(rows)} of {MEMORY_TEST_STEPS} steps, {mean} a step on average; "
            f"{layers} layers; longest learning part {summary['tested_length']['learning_tokens']} tokens.\n"
            f"- Record: results/training/memory-test-{number:02d}.json\n"
        )
    echo(
        f"Memory test {number:02d} {verdict}: peak footprint {_gb(result.peak_footprint_gb)}, "
        f"mlx peak {_gb(peak_mlx)} (limit {LIMIT_GB} GB)."
    )
    echo(
        f"Written: results/training/memory-test-{number:02d}.json and a result in {entry.name}"
    )
    if result.stop_reason:
        print(f"train: {result.status}: {result.stop_reason}", file=sys.stderr)
    return 0 if passed else 1


def tracer(
    steps: int, save_every: int, layers: int, paths: Paths, child: list[str], echo
) -> int:
    if not 1 <= save_every <= steps:
        raise TrainError("--save-every must be between 1 and --steps")
    folder = paths.work / "tracer"
    if folder.exists():
        shutil.rmtree(folder)  # the tracer is scratch: each run starts clean
    folder.mkdir(parents=True)
    hashes = fixture_lines(folder)
    echo(
        f"Tracer: {steps} steps on the fixture lines, saving every {save_every}. Never counted."
    )
    record = {"run": "tracer", "counted": False, "line_files_sha256": hashes}
    job = Job(folder, steps, save_every, save_every, layers, "shuffle")
    result, _rows = train_job(job, paths, child, echo, record)
    if result.status != "complete":
        print(f"train: tracer {result.status}: {result.stop_reason}", file=sys.stderr)
        return 1
    echo(
        f"Tracer complete in {record['minutes']} minutes; peak {_gb(result.peak_footprint_gb)}."
    )
    last = folder / "adapters" / f"step-{record['copies'][-1]['step']:04d}"
    echo(
        f"Copies: {', '.join(paths.shown(folder / 'adapters' / f'step-{c['step']:04d}') for c in record['copies'])}"
    )
    echo(
        f"Loss log: {paths.shown(folder / 'loss.csv')}. This practice run is never counted."
    )
    echo(
        f"Score the last copy: python -m lab.bakeoff run --model {MODEL} --adapter {paths.shown(last)} "
        f"--limit 5 --out work/tracer/score"
    )
    return 0


EARLY_LOOK_PASSES = 2  # the default (D-S2-28); --passes changes it (D-S2-30)
MAX_PASSES = 10


def early_look_name(count: int, passes: int) -> str:
    """early-look-200 for the default two passes, early-look-200-p5 otherwise."""
    return f"early-look-{count}" + (
        "" if passes == EARLY_LOOK_PASSES else f"-p{passes}"
    )


def early_look_rows(batches: int, paths: Paths) -> tuple[list[dict], dict[str, str]]:
    """Every example in batches 1 to N, once each batch is accepted and unchanged."""
    rows, shas = [], {}
    for batch in range(1, batches + 1):
        path = examples.batch_path(paths.root, batch)
        if not path.is_file():
            raise TrainError(f"no batch file {path.name}")
        state = load_state(paths.root, batch)
        if not state or state.get("status") != "accepted":
            raise TrainError(
                f"batch {batch:02d} is not accepted by the spot-check yet; run "
                f"python -m lab.examples spotcheck --batch {batch} first"
            )
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        if sha != state.get("accepted_sha256"):
            raise TrainError(
                f"{path.name} has changed since the owner accepted it; the spot-check "
                "must be redone before training on it"
            )
        shas[str(batch)] = sha
        rows += examples.load_examples(path)
    if barred := [r["id"] for r in rows if r.get("never_train")]:
        raise TrainError(f"marked never-train: {', '.join(barred)}")
    return rows, shas


def early_look(
    batches: int,
    paths: Paths,
    child: list[str],
    echo,
    passes: int = EARLY_LOOK_PASSES,
) -> int:
    """Train on batches 1 to N, two passes, one save at the end (D-S2-28)."""
    if batches < 1:
        raise TrainError("--batches must be 1 or more")
    if not 1 <= passes <= MAX_PASSES:
        raise TrainError(f"--passes must be between 1 and {MAX_PASSES}")
    rows, shas = early_look_rows(batches, paths)
    count = len(rows)
    name = early_look_name(count, passes)
    record_path = paths.results / f"{name}.json"
    if (
        record_path.is_file()
        and json.loads(record_path.read_text())["status"] == "complete"
    ):
        raise TrainError(
            f"{paths.shown(record_path)} already exists: a look is trained and counted once"
        )
    entry = notebook_entry(
        paths, "early-look", count, None if passes == EARLY_LOOK_PASSES else passes
    )
    data = BAKEOFF_PROMPT.read_bytes()
    if hashlib.sha256(data).hexdigest() != BAKEOFF_PROMPT_SHA256:
        raise TrainError(f"{BAKEOFF_PROMPT.name} differs from the pinned exam prompt")
    folder = paths.work / name
    if folder.exists():
        shutil.rmtree(folder)  # scratch from an earlier, unrecorded attempt
    hashes = examples.build_lines(rows, data.decode("utf-8"), folder, set())
    if problems := examples.check_lines(folder / "train.jsonl", data.decode("utf-8")):
        raise TrainError("; ".join(problems))
    steps = passes * count
    layers = SETTINGS["layers"]
    echo(
        f"Early look: {count} examples from batches 1 to {batches}, {passes} passes "
        f"({steps} steps), {layers} layers, one save at the end, limit {LIMIT_GB} GB."
    )
    if record_path.is_file():  # an earlier stopped attempt is kept, never overwritten
        attempt = 1
        while (paths.results / f"{name}-attempt-{attempt}.json").exists():
            attempt += 1
        for old, new in ((".json", ".json"), ("-loss.csv", "-loss.csv")):
            src = paths.results / f"{name}{old}"
            if src.is_file():
                src.rename(paths.results / f"{name}-attempt-{attempt}{new}")
    record = {"early_look": count, "passes": passes, "notebook": paths.shown(entry)}
    job = Job(folder, steps, steps, 0, layers, "shuffle")
    try:
        result, step_rows = train_job(job, paths, child, echo, record)
    except BaseException as exc:  # a crash still leaves its record, Ctrl-C included
        crashed = ChildResult(
            "crashed", scrub(f"{type(exc).__name__}: {exc}", paths), None
        )
        record.setdefault("settings", {**SETTINGS, "layers": layers, "steps": steps})
        record.setdefault("mlx_lm_version", _mlx_lm_version())
        done = []  # the steps that ran before the crash, from the loss log
        if (folder / "loss.csv").is_file():
            with (folder / "loss.csv").open(encoding="utf-8") as f:
                done = [
                    {"train_loss": float(r["train_loss"])}
                    for r in csv.DictReader(f)
                    if r.get("train_loss")
                ]
        _write_early_look(
            paths, folder, entry, batches, shas, hashes, crashed, done, record
        )
        raise
    final, summary = _write_early_look(
        paths, folder, entry, batches, shas, hashes, result, step_rows, record
    )
    if not final:
        print(
            f"train: early look {result.status}: {result.stop_reason}", file=sys.stderr
        )
        return 1
    score, evaluate = _score_commands(count, passes)
    echo(
        f"Early look {count} complete in {summary['minutes']} minutes; "
        f"peak {_gb(result.peak_footprint_gb)}."
    )
    echo(
        f"Written: results/training/{name}.json, its loss log, and a result in {entry.name}"
    )
    echo(f"Score the final copy: {score}")
    echo(f"Then: {evaluate}")
    return 0


def _score_commands(count: int, passes: int) -> tuple[str, str]:
    name = early_look_name(count, passes)
    out = f"results/early-look/{name.removeprefix('early-look-')}"
    copy = f"work/{name}/adapters/step-{passes * count:04d}"
    return (
        (f"python -m lab.bakeoff run --model {MODEL} --adapter {copy} --out {out}"),
        f"python -m lab.evaluate --gold data/gold/gold-v2.jsonl --run {out}/",
    )


def _write_early_look(
    paths: Paths,
    folder: Path,
    entry: Path,
    batches: int,
    shas: dict[str, str],
    hashes: dict[str, str],
    result: ChildResult,
    step_rows: list[dict],
    record: dict,
) -> tuple[dict | None, dict]:
    """Write the committed record, its loss log and the notebook result; return the final copy."""
    count, passes = record["early_look"], record["passes"]
    steps = passes * count
    name = early_look_name(count, passes)
    losses = [
        r["train_loss"]
        for r in step_rows
        if isinstance(r.get("train_loss"), (int, float))
    ]

    def mean(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 5) if values else None

    copies = record.get("copies", [])
    final = copies[-1] if result.status == "complete" and copies else None
    summary = {
        "early_look": count,
        "decision": "D-S2-28" if passes == EARLY_LOOK_PASSES else "D-S2-30",
        "date": datetime.date.today().isoformat(),
        "examples": count,
        "batches": list(range(1, batches + 1)),
        "batch_sha256": shas,
        "line_files_sha256": hashes,
        "steps": steps,
        "passes": passes,
        "validation": False,
        "settings": record["settings"],
        "base_model": MODEL,
        "base_revision": load_registry(REGISTRY_PATH).get_entry(MODEL).revision,
        "mlx_lm_version": record["mlx_lm_version"],
        "limit_gb": LIMIT_GB,
        "status": result.status,
        "stop_reason": result.stop_reason,
        "steps_done": len(step_rows),
        "peak_footprint_gb": result.peak_footprint_gb,
        "minutes": record.get("minutes"),
        "mean_loss": {
            "first_pass": mean(losses[:count]),
            "last_pass": mean(losses[(passes - 1) * count :]),
            "by_pass": [
                mean(losses[k * count : (k + 1) * count]) for k in range(passes)
            ],
        },
        "final_copy": final,
        "notebook": paths.shown(entry),
    }
    paths.results.mkdir(parents=True, exist_ok=True)
    _write_json(paths.results / f"{name}.json", summary)
    if (folder / "loss.csv").is_file():
        shutil.copyfile(folder / "loss.csv", paths.results / f"{name}-loss.csv")
    stop = f" ({result.stop_reason})" if result.stop_reason else ""
    with entry.open("a", encoding="utf-8") as f:
        f.write(
            f"\n## Result (written by lab.train)\n\n"
            f"- Early look {count}: {result.status}{stop}; {len(step_rows)} of {steps} "
            f"steps in {summary['minutes'] if summary['minutes'] is not None else 'an unmeasured number of'} minutes; peak footprint "
            f"{_gb(result.peak_footprint_gb)} against the {LIMIT_GB} GB limit.\n"
            f"- Mean training loss: first pass {summary['mean_loss']['first_pass']}, "
            f"last pass {summary['mean_loss']['last_pass']}.\n"
            f"- Record: results/training/{name}.json\n"
        )
        if final:
            score, evaluate = _score_commands(count, passes)
            f.write(f"- Score it: `{score}`, then `{evaluate}`\n")
    return final, summary


def main(
    argv: list[str] | None = None,
    paths: Paths | None = None,
    child: list[str] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description="Training commands (slice 2).")
    sub = parser.add_subparsers(dest="command", required=True)
    mem = sub.add_parser(
        "memory-test", help="10 steps on the 10 longest lines, under the memory guard"
    )
    mem.add_argument("--lines", choices=("fixture", "frozen"), required=True)
    mem.add_argument("--layers", type=int, default=SETTINGS["layers"])
    tr = sub.add_parser(
        "tracer", help="a short practice run on the fixture lines, in work/"
    )
    tr.add_argument("--steps", type=int, default=20)
    tr.add_argument("--save-every", type=int, default=10)
    tr.add_argument("--layers", type=int, default=SETTINGS["layers"])
    look = sub.add_parser(
        "early-look", help="passes over accepted batches 1 to N (D-S2-28, D-S2-30)"
    )
    look.add_argument("--batches", type=int, required=True)
    look.add_argument("--passes", type=int, default=EARLY_LOOK_PASSES)
    args = parser.parse_args(argv)
    paths = paths or Paths(ROOT)
    child = child or CHILD
    if paths.root == ROOT:
        _stop_on_hangup_or_term()  # a closed terminal stops the child, like Ctrl-C
    try:
        if args.command == "early-look":
            return early_look(args.batches, paths, child, print, args.passes)
        if not 1 <= args.layers <= 24:
            raise TrainError("--layers must be between 1 and 24")
        if args.command == "memory-test":
            return memory_test(args.lines, args.layers, paths, child, print)
        return tracer(args.steps, args.save_every, args.layers, paths, child, print)
    except (TrainError, examples.ExampleError, OSError) as exc:
        print(f"train: {scrub(str(exc), paths)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
