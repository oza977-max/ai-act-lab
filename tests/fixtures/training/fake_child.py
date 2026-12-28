"""A stand-in training child for the lab.train tests: a real process, no model.

It reads the same config as lab.trainchild and prints the same JSON lines, so the
parent's watchdog, loss log, step folders and records are tested without mlx.
FAKE_CHILD_HOLD_MB makes it hold that much real memory (to trip the watchdog);
FAKE_CHILD_FAIL makes it report an error and exit non-zero ("oom": a memory error);
FAKE_CHILD_SAVE_MISSING reports a save it never wrote, then hangs; FAKE_CHILD_PEAK sets the
mlx peak it reports each step.
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path


def emit(**fields):
    print(json.dumps(fields), flush=True)


parser = argparse.ArgumentParser()
parser.add_argument("--config", type=Path, required=True)
config_path = parser.parse_args().config
config = json.loads(config_path.read_text(encoding="utf-8"))
(config_path.parent / "child.pid").write_text(str(os.getpid()))
failure = os.environ.get("FAKE_CHILD_FAIL")
if failure == "oom":
    emit(
        event="error",
        message="RuntimeError: [metal::malloc] Unable to allocate 2147483648 bytes",
    )
    sys.exit(1)
if failure:
    emit(
        event="error",
        message=f"LineError: {config_path} does not begin with the exam instructions",
    )
    sys.exit(1)
train = Path(config["train"]).read_text(encoding="utf-8").splitlines()
adapter_dir = Path(config["adapter_dir"])
adapter_dir.mkdir(parents=True, exist_ok=True)
(adapter_dir / "adapter_config.json").write_text(
    json.dumps(
        {
            "fine_tune_type": "lora",
            "num_layers": config["layers"],
            "lora_parameters": {
                "rank": config["rank"],
                "scale": config["scale"],
                "dropout": config["dropout"],
            },
        }
    )
    + "\n"
)
emit(
    event="loaded",
    prefix_tokens=4542,
    train_lines=len(train),
    valid_lines=2,
    longest_line_tokens=4904,
    longest_learning_tokens=362,
    trainable_parameters=1000,
)
held = []
hold_mb = int(os.environ.get("FAKE_CHILD_HOLD_MB", "0"))
for step in range(1, config["steps"] + 1):
    if hold_mb:
        block = bytearray(hold_mb * 1024 * 1024)
        block[::4096] = b"x" * len(block[::4096])  # touch every page
        held.append(block)
        time.sleep(1.5)
    report = {"step": step, "train_loss": round(1.0 / step, 5), "learning_tokens": 362}
    if config.get("val_every") and step % config["val_every"] == 0:
        report["val_loss"] = round(1.2 / step, 5)
    report.update(
        peak_memory_gb=float(os.environ.get("FAKE_CHILD_PEAK", "4.8")), seconds=0.01
    )
    emit(**report)
    if os.environ.get("FAKE_CHILD_SAVE_MISSING"):
        emit(event="saved", step=step, file="never-written.safetensors")
        time.sleep(60)  # the parent must kill this process, not wait for it
    if step % config["save_every"] == 0 or step == config["steps"]:
        name = f"{step:07d}_adapters.safetensors"
        (adapter_dir / name).write_bytes(f"weights at step {step}".encode())
        emit(event="saved", step=step, file=name)
emit(event="done")
