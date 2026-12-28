"""Spike P5-C01: does our own training step work on this model and machine?

A time-boxed experiment, not production code (specs-002/cross-cutting.md ADR-023,
ADR-024). It answers four questions before any training example is written:

1. Token contract: do the training line's tokens begin with exactly the tokens the
   exam runner feeds the model?
2. Gradient test: on a short line, does the two-part step (instructions read without
   learning, carried cache, then case and answer with learning) give the same learning
   signal as a plain full pass with the instructions excluded from learning?
3. Does the loss fall over a few steps on a full-length (about 5,000-token) line?
4. How much memory (two measures) and how many seconds per step does it take?

Run it from the repository root:  .venv/bin/python spikes/p5c01_training_step.py
The parent process starts one child per phase and watches the child's physical
memory footprint; above 6.5 GB it stops the child. Results go to
spikes/p5c01-results.json.
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

RESULTS = ROOT / "spikes" / os.environ.get("SPIKE_RESULTS", "p5c01-results.json")
EXAM_PROMPT = ROOT / "prompts" / "zero-shot-v3.txt"  # the exam prompt the runner uses (lab.bakeoff.BAKEOFF_PROMPT)
LIMIT_GB = 6.5
LORA = {"rank": 8, "scale": 20.0, "dropout": 0.0}
LAYERS = int(os.environ.get("SPIKE_LAYERS", "8"))
CACHE_LIMIT_GB = os.environ.get("SPIKE_CACHE_LIMIT_GB")  # mlx buffer cache cap; unset = mlx default
LEARNING_RATE = 1e-4
STEPS = int(os.environ.get("SPIKE_STEPS", "6"))

# A fresh fictional case written for this spike only (never training or test data).
FIXTURE_CASE = (
    "The fictional Harrowmere Water Board wants to deploy an AI system that watches "
    "pressure, flow and valve readings across its drinking-water network and decides, "
    "without waiting for an engineer, when to close valves and divert supply during a "
    "suspected burst or contamination event. The board serves about 400,000 homes, two "
    "hospitals and a dialysis clinic. The system was trained on ten years of the board's "
    "own sensor logs and incident reports, together with simulated failures supplied by "
    "the vendor. Engineers see the system's actions on a control-room dashboard and can "
    "reverse them, but at night only one engineer is on duty and the system acts within "
    "seconds, before a person could review the decision. If the system closes the wrong "
    "valve, parts of the town could lose water pressure, and pressure loss can let "
    "contaminated groundwater enter the pipes. The board says the system is a safety "
    "component of the network's operation and will be part of its management of critical "
    "infrastructure. The vendor provides the software as a service, updates the model "
    "every quarter and keeps the logs for six months. No personal data about customers "
    "is used. The board asks whether the system falls under the AI Act and, if so, what "
    "kind of obligations apply to it."
)
FIXTURE_ANSWER = {
    "tier": "high-risk",
    "route": "annex-iii",
    "annex_iii_area": 2,
    "annex_iii_point": None,
    "annex_i_legislation": None,
    "art50_flag": False,
    "articles": ["Art. 6(2)", "Annex III point 2"],
    "review_reason": None,
    "reason": (
        "An AI safety component in the operation of a water supply network is listed "
        "as critical infrastructure in Annex III."
    ),
}

SHORT_INSTRUCTIONS = (
    "Read the case between the markers and answer with one JSON record. "
    "<<<CASE\n{case_description}\nCASE>>>"
)
SHORT_CASE = "A fictional bakery uses a spam filter on its contact form."
SHORT_ANSWER = {"tier": "minimal-risk", "reason": "A spam filter is not listed."}


# ---------------------------------------------------------------- parent (watchdog)


class _RusageV0(ctypes.Structure):
    _fields_ = [
        ("ri_uuid", ctypes.c_uint8 * 16),
        ("ri_user_time", ctypes.c_uint64),
        ("ri_system_time", ctypes.c_uint64),
        ("ri_pkg_idle_wkups", ctypes.c_uint64),
        ("ri_interrupt_wkups", ctypes.c_uint64),
        ("ri_pageins", ctypes.c_uint64),
        ("ri_wired_size", ctypes.c_uint64),
        ("ri_resident_size", ctypes.c_uint64),
        ("ri_phys_footprint", ctypes.c_uint64),
        ("ri_proc_start_abstime", ctypes.c_uint64),
        ("ri_proc_exit_abstime", ctypes.c_uint64),
    ]


_LIBPROC = ctypes.CDLL("/usr/lib/libproc.dylib")


def physical_footprint_gb(pid: int) -> float | None:
    """macOS physical footprint of a process (includes its GPU allocations)."""
    info = _RusageV0()
    if _LIBPROC.proc_pid_rusage(pid, 0, ctypes.byref(info)) != 0:
        return None
    return info.ri_phys_footprint / 1e9


def run_phase(phase: str) -> dict:
    child = subprocess.Popen(
        [sys.executable, __file__, "--child", phase],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=ROOT,
    )
    lines: list[dict] = []
    stderr: list[str] = []

    def read_out():
        for line in child.stdout:
            line = line.strip()
            if line.startswith("{"):
                lines.append(json.loads(line))
                print(f"  [{phase}] {line[:200]}", flush=True)

    def read_err():
        stderr.extend(child.stderr)

    threads = [threading.Thread(target=f, daemon=True) for f in (read_out, read_err)]
    for t in threads:
        t.start()
    peak = 0.0
    stopped = None
    while child.poll() is None:
        gb = physical_footprint_gb(child.pid)
        if gb is not None:
            peak = max(peak, gb)
            if gb > LIMIT_GB:
                child.kill()
                stopped = f"stopped-memory: physical footprint {gb:.2f} GB > {LIMIT_GB} GB"
                break
        time.sleep(0.5)
    child.wait()
    for t in threads:
        t.join(timeout=5)
    return {
        "phase": phase,
        "exit_code": child.returncode,
        "stopped": stopped,
        "watchdog_peak_footprint_gb": round(peak, 3),
        "events": lines,
        "stderr_tail": "".join(stderr)[-1500:],
    }


def parent() -> int:
    results = {"date": time.strftime("%Y-%m-%d"), "limit_gb": LIMIT_GB, "layers": LAYERS,
               "cache_limit_gb": CACHE_LIMIT_GB, "phases": []}
    ok = True
    phases = sys.argv[2:] if len(sys.argv) > 2 and sys.argv[1] == "--only" else ("contract", "gradient", "steps")
    for phase in phases:
        print(f"phase {phase} ...", flush=True)
        outcome = run_phase(phase)
        results["phases"].append(outcome)
        passed = outcome["exit_code"] == 0 and any(
            e.get("passed") for e in outcome["events"] if "passed" in e
        )
        outcome["passed"] = passed
        print(f"phase {phase}: {'PASS' if passed else 'FAIL'}", flush=True)
        if not passed:
            ok = False
            break
    results["verdict"] = "pass" if ok else "fail"
    RESULTS.write_text(json.dumps(results, indent=2) + "\n")
    print(f"written {RESULTS.relative_to(ROOT)}; verdict {results['verdict']}")
    return 0 if ok else 1


# ---------------------------------------------------------------- child (mlx work)


def emit(**fields):
    print(json.dumps(fields), flush=True)


def load():
    import mlx.core as mx

    from lab.bakeoff import MlxGenerator, load_registry

    gen = MlxGenerator(load_registry().get_entry("qwen3.5-0.8b"))
    gen.load()
    mx.reset_peak_memory()
    return gen


def line_tokens(gen, instructions: str, case: str, answer: dict):
    """(ids, prefix_len, answer_start): the runner's tokens, then the answer and end of turn."""
    from lab.prompt import PLACEHOLDER

    tok = gen.tokenizer
    prompt = instructions.replace(PLACEHOLDER, case)
    rendered = gen.render(prompt)
    runner_ids = tok.encode(rendered, add_special_tokens=False)
    answer_ids = tok.encode(json.dumps(answer, ensure_ascii=False), add_special_tokens=False)
    eot = tok.convert_tokens_to_ids("<|im_end|>")
    ids = runner_ids + answer_ids + [eot]
    # The fixed prefix: tokens shared by this line and the same instructions with another case.
    other = tok.encode(gen.render(instructions.replace(PLACEHOLDER, "Z" * 5)), add_special_tokens=False)
    prefix_len = 0
    while prefix_len < min(len(other), len(runner_ids)) and other[prefix_len] == runner_ids[prefix_len]:
        prefix_len += 1
    return ids, runner_ids, prefix_len, len(runner_ids)


def add_lora(model, layers: int, seed: int, nonzero_b: bool):
    import mlx.core as mx
    from mlx.utils import tree_flatten, tree_map
    from mlx_lm.tuner.utils import linear_to_lora_layers

    mx.random.seed(seed)
    model.freeze()
    linear_to_lora_layers(model, layers, LORA)
    if nonzero_b:  # LoRA starts with B = 0; give B values so every gradient is non-zero
        params = model.trainable_parameters()
        params = tree_map(lambda p: p, params)
        flat = tree_flatten(params)
        new = [(k, mx.random.normal(v.shape) * 0.01 if k.endswith("lora_b") else v) for k, v in flat]
        from mlx.utils import tree_unflatten

        model.update(tree_unflatten(new))
    mx.eval(model.parameters())
    return sum(v.size for _, v in tree_flatten(model.trainable_parameters()))


def head(model, hidden):
    lm = model.language_model
    if lm.args.tie_word_embeddings:
        return lm.model.embed_tokens.as_linear(hidden)
    return lm.lm_head(hidden)


def prefix_cache(model, ids, prefix_len, kernel: bool):
    """Run the instructions without learning and keep the cache (inference mode = fast kernel)."""
    import mlx.core as mx

    cache = model.make_cache()
    if kernel:
        model.eval()
    else:
        model.train()
    model.language_model.model(mx.array([ids[:prefix_len]]), cache=cache)
    for c in cache:
        if hasattr(c, "keys") and c.keys is not None:
            c.keys = mx.stop_gradient(c.keys)
            c.values = mx.stop_gradient(c.values)
        elif hasattr(c, "cache"):
            c.cache = [None if x is None else mx.stop_gradient(x) for x in c.cache]
    mx.eval([c.state for c in cache])
    model.train()
    return cache


def answer_loss(model, ids, start, answer_start, cache):
    """Cross-entropy on the answer tokens, output layer only at answer positions."""
    import mlx.core as mx
    from mlx import nn

    inputs = mx.array([ids[start:-1]])
    hidden = model.language_model.model(inputs, cache=cache)
    first = answer_start - 1 - start  # the position that predicts the first answer token
    logits = head(model, hidden[:, first:, :]).astype(mx.float32)
    targets = mx.array([ids[answer_start:]])
    return nn.losses.cross_entropy(logits, targets).mean()


def two_part_grads(model, ids, prefix_len, answer_start, kernel=True):
    from mlx import nn

    cache = prefix_cache(model, ids, prefix_len, kernel)

    def loss_fn(m):
        return answer_loss(m, ids, prefix_len, answer_start, cache)

    return nn.value_and_grad(model, loss_fn)(model)


def full_grads(model, ids, prefix_len, answer_start, cut_prefix: bool):
    """A plain full pass, no cache, in training mode.

    With cut_prefix, every LoRA layer uses its weights as constants at the instruction
    positions: the instructions are read but not learned from, which is what the
    two-part step claims to compute. Without it, this is the naive full pass.
    """
    import mlx.core as mx
    from mlx import nn
    from mlx_lm.tuner.lora import LoRALinear

    full_len = len(ids) - 1
    original = LoRALinear.__call__

    def split_call(self, x):
        if x.ndim != 3 or x.shape[1] != full_len:
            return original(self, x)
        y = self.linear(x)
        pre = (x[:, :prefix_len] @ mx.stop_gradient(self.lora_a)) @ mx.stop_gradient(self.lora_b)
        suf = (x[:, prefix_len:] @ self.lora_a) @ self.lora_b
        return y + (self.scale * mx.concatenate([pre, suf], axis=1)).astype(x.dtype)

    def loss_fn(m):
        return answer_loss(m, ids, 0, answer_start, None)

    model.train()
    if cut_prefix:
        LoRALinear.__call__ = split_call
    try:
        return nn.value_and_grad(model, loss_fn)(model)
    finally:
        LoRALinear.__call__ = original


def compare(grads_a, grads_b) -> dict:
    import mlx.core as mx
    from mlx.utils import tree_flatten

    a = dict(tree_flatten(grads_a))
    b = dict(tree_flatten(grads_b))
    va = mx.concatenate([a[k].astype(mx.float32).reshape(-1) for k in sorted(a)])
    vb = mx.concatenate([b[k].astype(mx.float32).reshape(-1) for k in sorted(a)])
    cos = (va * vb).sum() / (mx.sqrt((va * va).sum()) * mx.sqrt((vb * vb).sum()))
    rel = mx.sqrt(((va - vb) ** 2).sum()) / mx.sqrt((vb * vb).sum())
    worst = max(
        (float(mx.abs(a[k] - b[k]).max() / (mx.abs(b[k]).max() + 1e-12)), k) for k in a
    )
    return {
        "cosine": float(cos),
        "relative_error": float(rel),
        "worst_tensor_relative_max_error": round(worst[0], 6),
        "worst_tensor": worst[1],
        "tensors": len(a),
    }


def phase_contract():
    from lab.prompt import PLACEHOLDER

    gen = load()
    instructions = EXAM_PROMPT.read_text()
    ids, _runner_ids, prefix_len, answer_start = line_tokens(
        gen, instructions, FIXTURE_CASE, FIXTURE_ANSWER
    )
    # The runner's own path: render, then encode as stream_generate does.
    rendered = gen.render(instructions.replace(PLACEHOLDER, FIXTURE_CASE))
    bos = gen.tokenizer.bos_token
    runner = gen.tokenizer.encode(
        rendered, add_special_tokens=bos is None or not rendered.startswith(bos)
    )
    match = ids[: len(runner)] == runner
    decoded_prefix_end = gen.tokenizer.decode(ids[prefix_len - 3 : prefix_len + 3])
    emit(
        check="token-contract",
        line_tokens=len(ids),
        prefix_tokens=prefix_len,
        case_and_prompt_end_tokens=answer_start - prefix_len,
        answer_tokens=len(ids) - answer_start,
        runner_tokens=len(runner),
        first_tokens_equal_runner=match,
        around_prefix_end=decoded_prefix_end,
        last_runner_tokens=gen.tokenizer.decode(runner[-8:]),
        passed=bool(match and 0 < prefix_len < answer_start < len(ids)),
    )


def phase_gradient():
    """The gradient test. The correctness check runs in 32-bit numbers, where rounding is
    tiny, so any real error in the carried cache would show. The 16-bit figures (the
    precision training uses) are recorded for information: there both methods round
    differently and agree only to a few per cent."""
    import mlx.core as mx

    gen = load()
    model = gen.model
    ids, _, prefix_len, answer_start = line_tokens(gen, SHORT_INSTRUCTIONS, SHORT_CASE, SHORT_ANSWER)
    trainable = add_lora(model, 4, seed=0, nonzero_b=True)

    def run_all():
        loss_two, g_two = two_part_grads(model, ids, prefix_len, answer_start, kernel=True)
        loss_ops, g_ops = two_part_grads(model, ids, prefix_len, answer_start, kernel=False)
        loss_ref, g_ref = full_grads(model, ids, prefix_len, answer_start, cut_prefix=True)
        loss_naive, g_naive = full_grads(model, ids, prefix_len, answer_start, cut_prefix=False)
        mx.eval(g_two, g_ops, g_ref, g_naive)
        return {
            "loss_two_part": float(loss_two),
            "loss_two_part_prefix_in_training_mode": float(loss_ops),
            "loss_full_reference": float(loss_ref),
            "loss_full_naive": float(loss_naive),
            "two_part_vs_reference": compare(g_two, g_ref),
            "two_part_prefix_training_mode_vs_reference": compare(g_ops, g_ref),
            "two_part_vs_naive_full_pass": compare(g_two, g_naive),
        }

    bf16 = run_all()
    model.set_dtype(mx.float32)
    f32 = run_all()
    passed = all(
        f32[k]["cosine"] > 0.9999 and f32[k]["relative_error"] < 1e-3
        for k in ("two_part_vs_reference", "two_part_prefix_training_mode_vs_reference")
    )
    emit(
        check="gradient-test",
        line_tokens=len(ids),
        prefix_tokens=prefix_len,
        trainable_parameters=trainable,
        float32=f32,
        bfloat16_for_information=bf16,
        rule="float32: cosine > 0.9999 and relative error < 0.001, both prefix modes",
        passed=passed,
    )


def phase_steps():
    import mlx.core as mx
    import mlx.optimizers as optim

    gen = load()
    if CACHE_LIMIT_GB is not None:
        mx.set_cache_limit(int(float(CACHE_LIMIT_GB) * 1e9))
    model = gen.model
    ids, _, prefix_len, answer_start = line_tokens(
        gen, EXAM_PROMPT.read_text(), FIXTURE_CASE, FIXTURE_ANSWER
    )
    trainable = add_lora(model, LAYERS, seed=0, nonzero_b=False)
    optimizer = optim.Adam(learning_rate=LEARNING_RATE)
    emit(event="start", line_tokens=len(ids), prefix_tokens=prefix_len, layers=LAYERS,
         trainable_parameters=trainable)
    losses = []
    for step in range(1, STEPS + 1):
        mx.reset_peak_memory()
        t0 = time.perf_counter()
        cache = prefix_cache(model, ids, prefix_len, kernel=True)
        t_prefix = time.perf_counter() - t0
        after_prefix = {"active_gb": round(mx.get_active_memory() / 1e9, 3),
                        "cache_gb": round(mx.get_cache_memory() / 1e9, 3),
                        "peak_gb": round(mx.get_peak_memory() / 1e9, 3)}
        mx.reset_peak_memory()
        from mlx import nn

        def loss_fn(m, cache=cache):
            return answer_loss(m, ids, prefix_len, answer_start, cache)

        loss, grads = nn.value_and_grad(model, loss_fn)(model)
        optimizer.update(model, grads)
        mx.eval(model.parameters(), optimizer.state, loss)
        seconds = time.perf_counter() - t0
        losses.append(float(loss))
        emit(step=step, train_loss=round(float(loss), 4), seconds=round(seconds, 2),
             prefix_seconds=round(t_prefix, 2), after_prefix=after_prefix,
             learning_part_peak_gb=round(mx.get_peak_memory() / 1e9, 3),
             cache_gb=round(mx.get_cache_memory() / 1e9, 3))
        del cache, grads
    falling = losses[-1] < losses[0]
    emit(check="steps", losses=losses, loss_falls=falling, passed=falling)


def child(phase: str) -> int:
    {"contract": phase_contract, "gradient": phase_gradient, "steps": phase_steps}[phase]()
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        sys.exit(child(sys.argv[2]))
    sys.exit(parent())
