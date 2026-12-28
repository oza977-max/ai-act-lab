"""The training child: our own training step and its per-step JSON lines (ADR-023).

`lab.train` starts this module as a child process with one JSON config file:

    python -m lab.trainchild --config <run-folder>/child-config.json

Before the first step, the frozen lower layers read the fixed exam instructions (the
prefix) once, and that work is kept (P5-C02). Each step the trained layers read them again,
in inference mode and without learning, because the adapter has changed; then it runs the case, the end of the prompt and
the answer with learning, continuing from that cache, and takes the loss on the answer
tokens only, computing the output layer only there. The P5-C01 spike proved this gives
the same gradients as a full pass that holds the instructions fixed (float32 relative
error 4e-6) and fits 6 layers in 5.3 GB (notebook/2026-12-28-01.md).

It prints one JSON object per line on stdout, which the parent reads:
- {"event": "loaded", ...} once the model, adapter and lines are ready;
- {"step", "train_loss", "peak_memory_gb", "seconds", "learning_tokens"} every step,
  with "val_loss" on steps where validation ran;
- {"event": "saved", "step", "file"} after each flat save in the adapter folder;
- {"event": "done"} at the end, or {"event": "error", "message"} before a non-zero exit.

mlx-lm's own trainer is not used: it compiles its step with mx.compile, which cannot
carry a per-step cache object (a deviation from the ADR-023 wording, recorded in the
P5-C01 handover).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from lab.bakeoff import CONFIG_FILE, ROOT, _scrub
from lab.prompt import fill, render_chat, runner_token_ids

END_OF_TURN = "<|im_end|>"
LAYER_NAMES = "language_model.model.layers."
ABOVE_THE_LAYERS = ("language_model.model.norm.", "language_model.lm_head.")


class LineError(Exception):
    """A training line that breaks the token contract (ADR-024)."""


# ---------- tokens (no mlx needed; tested with a stand-in tokenizer) ----------


def fixed_prefix(tokenizer, template: dict, prompt_text: str) -> list[int]:
    """The tokens every line shares: the rendered instructions up to the case.

    Found as the common start of two renders with different one-letter cases, so a
    token that merges across the case boundary is never counted as instructions.
    """
    a, b = (
        runner_token_ids(
            tokenizer, render_chat(tokenizer, fill(prompt_text, c), template)
        )
        for c in ("A", "Z")
    )
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return a[:n]


def line_ids(
    tokenizer,
    template: dict,
    prompt: str,
    completion: str,
    prefix: list[int] | None = None,
) -> tuple[list[int], int]:
    """(ids, answer_start): the runner's tokens for `prompt`, the answer, end of turn.

    Loss starts at `answer_start`, the first token after the runner's sequence.
    """
    runner = runner_token_ids(tokenizer, render_chat(tokenizer, prompt, template))
    if prefix is not None and runner[: len(prefix)] != list(prefix):
        raise LineError("the line does not begin with the exam instructions' tokens")
    end = tokenizer.convert_tokens_to_ids(END_OF_TURN)
    if not isinstance(end, int):
        raise LineError(f"the tokenizer has no {END_OF_TURN} token")
    answer = list(tokenizer.encode(completion, add_special_tokens=False))
    if not answer:
        raise LineError("the line has an empty answer")
    return runner + answer + [end], len(runner)


@dataclass
class Line:
    id: str
    ids: list[int]
    answer_start: int

    def learning_tokens(self, prefix_len: int) -> int:
        """Tokens run with learning: case, end of prompt and answer."""
        return len(self.ids) - 1 - prefix_len


def read_lines(
    path: Path, tokenizer, template: dict, prefix: list[int], max_tokens: int
) -> list[Line]:
    """Tokenise every line; a line longer than the ceiling is refused, never cut."""
    lines = []
    for number, raw in enumerate(
        Path(path).read_text(encoding="utf-8").splitlines(), 1
    ):
        if not raw.strip():
            continue
        row = json.loads(raw)
        try:
            ids, start = line_ids(
                tokenizer, template, row["prompt"], row["completion"], prefix
            )
        except LineError as exc:
            raise LineError(f"{Path(path).name} line {number}: {exc}") from exc
        if len(ids) > max_tokens:
            raise LineError(
                f"{Path(path).name} line {number}: {len(ids)} tokens, above the "
                f"{max_tokens}-token ceiling (lines are never cut)"
            )
        lines.append(Line(row.get("id", str(number)), ids, start))
    return lines


def step_order(lines: list[Line], prefix_len: int, order: str, seed: int):
    """Lines in training order, forever: shuffled each epoch, or longest learning part first."""
    if order == "longest-learning-first":
        ranked = sorted(
            lines, key=lambda l: l.learning_tokens(prefix_len), reverse=True
        )
        while True:
            yield from ranked
    if order != "shuffle":
        raise ValueError(f"unknown order {order!r}")
    rng = random.Random(seed)
    while True:
        epoch = list(lines)
        rng.shuffle(epoch)
        yield from epoch


def adapter_config(layers: int, rank: int, scale: float, dropout: float) -> dict:
    """The adapter_config.json mlx-lm's loader reads (mlx_lm.tuner.utils.load_adapters)."""
    return {
        "fine_tune_type": "lora",
        "num_layers": layers,
        "lora_parameters": {"rank": rank, "scale": scale, "dropout": dropout},
    }


# ---------- the training step (mlx) ----------


def head(model, hidden):
    lm = model.language_model
    if lm.args.tie_word_embeddings:
        return lm.model.embed_tokens.as_linear(hidden)
    return lm.lm_head(hidden)


def first_trained_layer(model) -> int:
    """The lowest layer holding a trainable weight, read from the model itself.

    Everything below it is frozen, so its work can be reused. A trainable weight the
    reuse does not know about (the word embeddings, say) is refused, never ignored.
    """
    from mlx.utils import tree_flatten

    lowest = len(model.language_model.model.layers)
    for name, _ in tree_flatten(model.trainable_parameters()):
        if name.startswith(LAYER_NAMES):
            lowest = min(lowest, int(name[len(LAYER_NAMES) :].split(".")[0]))
        elif not name.startswith(ABOVE_THE_LAYERS):
            raise ValueError(f"{name} is trainable and sits below the layers")
    return lowest


def run_layers(layers, hidden, cache):
    """mlx-lm's own layer loop (Qwen3_5TextModel.__call__), over some of the layers."""
    from mlx_lm.models.base import create_attention_mask, create_ssm_mask

    for layer, c in zip(layers, cache, strict=True):
        make_mask = create_ssm_mask if layer.is_linear else create_attention_mask
        hidden = layer(hidden, mask=make_mask(hidden, c), cache=c)
    return hidden


def copy_cache(cache):
    """Fresh cache objects with the same contents, cut off from learning.

    A model writes into the cache it is given, so stored work is only ever lent as a copy.
    """
    import mlx.core as mx
    from mlx_lm.models.cache import ArraysCache, KVCache

    copies = []
    for c in cache:
        if isinstance(c, KVCache):
            new = KVCache()
            keys, values = c.keys_and_values()
            new.keys, new.values = mx.stop_gradient(keys), mx.stop_gradient(values)
            new.offset = c.offset
        elif isinstance(c, ArraysCache):
            new = ArraysCache(len(c.cache))
            new.cache = [None if x is None else mx.stop_gradient(x) for x in c.cache]
        else:
            raise TypeError(f"cannot copy a {type(c).__name__}")
        copies.append(new)
    return copies


class FrozenLayers:
    """The frozen lower layers' work on the instructions, done once and reused (P5-C02).

    Nothing that depends on the adapter is stored here: the trained layers read the
    instructions again whenever the adapter has changed (`instructions`).
    """

    def __init__(self, model, prefix: list[int]):
        import mlx.core as mx

        self.model = model
        self.prefix_len = len(prefix)
        self.reused = first_trained_layer(model)  # how many layers are frozen
        text = model.language_model.model
        self.lower, self.upper = text.layers[: self.reused], text.layers[self.reused :]
        model.eval()
        self._cache = model.make_cache()[: self.reused]
        hidden = text.embed_tokens(mx.array([prefix]))
        self._prefix_hidden = mx.stop_gradient(
            run_layers(self.lower, hidden, self._cache)
        )
        mx.eval(self._prefix_hidden, [c.state for c in self._cache])

    def instructions(self):
        """The trained layers' cache after the instructions, with the adapter as it is now."""
        import mlx.core as mx

        self.model.eval()
        cache = self.model.make_cache()[self.reused :]
        run_layers(self.upper, self._prefix_hidden, cache)
        cache = copy_cache(cache)
        mx.eval([c.state for c in cache])
        return cache

    def case_and_answer(self, line: Line):
        """The frozen layers' output for the rest of the line, continuing the instructions."""
        import mlx.core as mx

        self.model.eval()
        inputs = mx.array([line.ids[self.prefix_len : -1]])
        hidden = self.model.language_model.model.embed_tokens(inputs)
        hidden = run_layers(self.lower, hidden, copy_cache(self._cache))
        hidden = mx.stop_gradient(hidden)
        mx.eval(hidden)
        return hidden

    def loss(self, line: Line, hidden, cache):
        """The answer loss, from the first trained layer up."""
        hidden = run_layers(self.upper, hidden, cache)
        hidden = self.model.language_model.model.norm(hidden)
        return loss_on_answer(self.model, line, self.prefix_len, hidden)


def loss_on_answer(model, line: Line, prefix_len: int, hidden):
    """Mean cross-entropy over the answer tokens; the output layer runs only there."""
    import mlx.core as mx
    from mlx import nn

    first = line.answer_start - 1 - prefix_len  # predicts the first answer token
    logits = head(model, hidden[:, first:, :]).astype(mx.float32)
    targets = mx.array([line.ids[line.answer_start :]])
    return nn.losses.cross_entropy(logits, targets).mean()


def answer_loss(model, line: Line, prefix_len: int, cache):
    """The answer loss through mlx-lm's whole model: the reference the tests compare with."""
    import mlx.core as mx

    inputs = mx.array([line.ids[prefix_len:-1]])
    hidden = model.language_model.model(inputs, cache=cache)
    return loss_on_answer(model, line, prefix_len, hidden)


def step_grads(model, line: Line, frozen: FrozenLayers):
    """(loss, gradients) of the two-part step for one line."""
    from mlx import nn

    cache = frozen.instructions()
    hidden = frozen.case_and_answer(line)
    model.train()
    return nn.value_and_grad(model, lambda _: frozen.loss(line, hidden, cache))(model)


def validation_loss(model, lines: list[Line], frozen: FrozenLayers) -> float:
    """Mean answer loss over every validation line (val_batches -1), the same two parts.

    The adapter does not change during validation, so the instructions are read once.
    """
    import mlx.core as mx

    cache = frozen.instructions()
    total = 0.0
    for line in lines:
        loss = frozen.loss(line, frozen.case_and_answer(line), copy_cache(cache))
        mx.eval(loss)
        total += float(loss)
    model.train()
    return total / len(lines)


def add_lora(model, layers: int, rank: int, scale: float, dropout: float) -> int:
    """Freeze the base model and put LoRA on the last `layers` layers; trainable count."""
    from mlx.utils import tree_flatten
    from mlx_lm.tuner.utils import linear_to_lora_layers

    model.freeze()
    linear_to_lora_layers(
        model, layers, {"rank": rank, "scale": scale, "dropout": dropout}
    )
    return sum(v.size for _, v in tree_flatten(model.trainable_parameters()))


def save_adapter(model, path: Path) -> None:
    import mlx.core as mx
    from mlx.utils import tree_flatten

    mx.save_safetensors(str(path), dict(tree_flatten(model.trainable_parameters())))


# ---------- the child process ----------


def emit(**fields) -> None:
    print(json.dumps(fields), flush=True)


def train(config: dict) -> None:
    import mlx.core as mx
    import mlx.optimizers as optim

    from lab.bakeoff import MlxGenerator, load_registry

    mx.random.seed(config["seed"])
    generator = MlxGenerator(load_registry().get_entry(config["model"]))
    generator.load()  # the pinned snapshot, after slice 1's file and weight checks
    mx.set_cache_limit(int(config["cache_limit_gb"] * 1e9))
    model, tokenizer, template = (
        generator.model,
        generator.tokenizer,
        generator.template,
    )
    prompt_text = Path(config["prompt_file"]).read_text(encoding="utf-8")
    prefix = fixed_prefix(tokenizer, template, prompt_text)
    ceiling = config["max_tokens"]
    train_lines = read_lines(
        Path(config["train"]), tokenizer, template, prefix, ceiling
    )
    valid_lines = (
        read_lines(Path(config["valid"]), tokenizer, template, prefix, ceiling)
        if config.get("valid")
        else []
    )
    if not train_lines:
        raise LineError("no training lines")
    trainable = add_lora(
        model, config["layers"], config["rank"], config["scale"], config["dropout"]
    )
    adapter_dir = Path(config["adapter_dir"])
    adapter_dir.mkdir(parents=True, exist_ok=True)
    (adapter_dir / CONFIG_FILE).write_text(
        json.dumps(
            adapter_config(
                config["layers"], config["rank"], config["scale"], config["dropout"]
            ),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    frozen = FrozenLayers(model, prefix)
    every = train_lines + valid_lines
    emit(
        event="loaded",
        prefix_tokens=len(prefix),
        train_lines=len(train_lines),
        valid_lines=len(valid_lines),
        longest_line_tokens=max(len(l.ids) for l in every),
        longest_learning_tokens=max(l.learning_tokens(len(prefix)) for l in every),
        trainable_parameters=trainable,
        reused_layers=frozen.reused,
    )
    optimizer = optim.Adam(learning_rate=config["learning_rate"])
    order = step_order(train_lines, len(prefix), config["order"], config["seed"])
    for step in range(1, config["steps"] + 1):
        line = next(order)
        mx.reset_peak_memory()
        started = time.perf_counter()
        loss, grads = step_grads(model, line, frozen)
        optimizer.update(model, grads)
        mx.eval(model.parameters(), optimizer.state, loss)
        del grads
        report = {
            "step": step,
            "train_loss": round(float(loss), 5),
            "learning_tokens": line.learning_tokens(len(prefix)),
        }
        validate_now = bool(
            valid_lines and config["val_every"] and step % config["val_every"] == 0
        )
        if validate_now:
            report["val_loss"] = round(validation_loss(model, valid_lines, frozen), 5)
        report["peak_memory_gb"] = round(mx.get_peak_memory() / 1e9, 3)
        report["seconds"] = round(time.perf_counter() - started, 2)
        emit(**report)
        if step % config["save_every"] == 0 or step == config["steps"]:
            name = f"{step:07d}_adapters.safetensors"  # flat, as mlx-lm names its saves
            save_adapter(model, adapter_dir / name)
            emit(event="saved", step=step, file=name)
    emit(event="done")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Training child (run by lab.train).")
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        train(json.loads(args.config.read_text(encoding="utf-8")))
    except Exception as exc:  # noqa: BLE001 - every failure is reported to the parent
        text = f"{type(exc).__name__}: {exc}".replace(str(ROOT), ".")
        emit(event="error", message=_scrub(text)[:500])  # scrubbed before it is cut
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
