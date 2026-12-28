"""P5-C01: the gradient test (cross-cutting ADR-023; forward note FN-001).

Our two-part step (lab.trainchild.step_grads) must give the same gradients as a
plain full pass in which every LoRA layer treats its weights as constants at the
instruction positions. It runs in 32-bit numbers: in 16-bit both methods round
differently and agree only to a few per cent (notebook/2026-12-28-01.md).

Skipped automatically when Qwen3.5-0.8B is not in the local cache.
"""

import json
from pathlib import Path

import pytest
from test_p1c02_smoke_acceptance import model_cached

from lab.prompt import fill
from lab.trainchild import (
    FrozenLayers,
    Line,
    add_lora,
    answer_loss,
    fixed_prefix,
    line_ids,
    step_grads,
)

FIXTURE = Path(__file__).parent / "fixtures" / "training" / "fixture-examples.jsonl"
SHORT_PROMPT = (
    "Read the case between the markers and answer with one JSON record. "
    "<<<CASE\n{case_description}\nCASE>>>"
)
CASE = "A fictional bakery uses a spam filter on its contact form."
ANSWER = json.dumps({"tier": "minimal", "reason": "A spam filter is not a listed use."})


def full_pass_grads(model, line: Line, prefix_len: int):
    """The reference: one pass, no cache, instructions read but not learned from."""
    import mlx.core as mx
    from mlx import nn
    from mlx_lm.tuner.lora import LoRALinear

    width = len(line.ids) - 1
    original = LoRALinear.__call__

    def split_call(self, x):
        if x.ndim != 3 or x.shape[1] != width:
            return original(self, x)
        frozen_a, frozen_b = (
            mx.stop_gradient(self.lora_a),
            mx.stop_gradient(self.lora_b),
        )
        pre = (x[:, :prefix_len] @ frozen_a) @ frozen_b
        rest = (x[:, prefix_len:] @ self.lora_a) @ self.lora_b
        return self.linear(x) + (
            self.scale * mx.concatenate([pre, rest], axis=1)
        ).astype(x.dtype)

    model.train()
    LoRALinear.__call__ = split_call
    try:
        return nn.value_and_grad(model, lambda m: answer_loss(m, line, 0, None))(model)
    finally:
        LoRALinear.__call__ = original


def flat(grads):
    import mlx.core as mx
    from mlx.utils import tree_flatten

    items = dict(tree_flatten(grads))
    return mx.concatenate(
        [items[k].astype(mx.float32).reshape(-1) for k in sorted(items)]
    )


@pytest.mark.skipif(
    not model_cached(), reason="Qwen3.5-0.8B 4-bit not in the local cache"
)
def test_two_part_step_gradients_equal_the_full_pass_in_float32():
    import mlx.core as mx

    from lab.bakeoff import MlxGenerator, load_registry

    gen = MlxGenerator(load_registry().get_entry("qwen3.5-0.8b"))
    gen.load()
    model, tok, template = gen.model, gen.tokenizer, gen.template
    prefix = fixed_prefix(tok, template, SHORT_PROMPT)
    ids, start = line_ids(tok, template, fill(SHORT_PROMPT, CASE), ANSWER, prefix)
    line = Line("short", ids, start)
    add_lora(model, layers=4, rank=8, scale=20.0, dropout=0.0)
    mx.random.seed(0)
    for _, module in model.named_modules():  # lora_b starts at zero; make it bite
        if hasattr(module, "lora_b"):
            module.lora_b = mx.random.normal(module.lora_b.shape) * 0.01
    model.set_dtype(mx.float32)

    _, ours = step_grads(model, line, FrozenLayers(model, prefix))
    _, reference = full_pass_grads(model, line, len(prefix))
    a, b = flat(ours), flat(reference)
    mx.eval(a, b)
    cosine = float((a * b).sum() / (mx.sqrt((a * a).sum()) * mx.sqrt((b * b).sum())))
    relative = float(mx.sqrt(((a - b) ** 2).sum()) / mx.sqrt((b * b).sum()))
    assert float(mx.sqrt((b * b).sum())) > 0, "the reference gradients must not be zero"
    assert cosine > 0.9999 and relative < 1e-3, (cosine, relative)


class Captured(Exception):
    """Raised by the stand-in for mlx-lm's generation step once it has the prompt."""


def exam_generator():
    from lab.bakeoff import MlxGenerator, load_registry

    gen = MlxGenerator(load_registry().get_entry("qwen3.5-0.8b"))
    gen.load()
    return gen


@pytest.mark.skipif(
    not model_cached(), reason="Qwen3.5-0.8B 4-bit not in the local cache"
)
def test_adr_024_a_written_line_holds_the_exams_own_tokens(tmp_path, monkeypatch):
    """A line read by the child starts with exactly the ids the exam generates from."""
    import importlib

    from lab.bakeoff import BAKEOFF_PROMPT
    from lab.examples import build_lines, completion_text, load_examples
    from lab.trainchild import END_OF_TURN, read_lines

    gen = exam_generator()
    prompt_text = BAKEOFF_PROMPT.read_text(encoding="utf-8")
    rows = load_examples(FIXTURE)[:1]
    build_lines(rows, prompt_text, tmp_path, valid_ids=set())
    prefix = fixed_prefix(gen.tokenizer, gen.template, prompt_text)
    (line,) = read_lines(
        tmp_path / "train.jsonl", gen.tokenizer, gen.template, prefix, 5376
    )

    seen = {}
    generate_module = importlib.import_module("mlx_lm.generate")

    def capture(prompt, model, *args, **kwargs):
        seen["ids"] = [int(t) for t in prompt.tolist()]
        raise Captured

    monkeypatch.setattr(generate_module, "generate_step", capture)
    with pytest.raises(Captured):
        gen.generate(fill(prompt_text, rows[0]["description"]))
    exam = seen["ids"]

    assert line.ids[: line.answer_start] == exam, (
        "the line's prompt is the exam's prompt"
    )
    assert line.ids[: len(prefix)] == exam[: len(prefix)], (
        "the frozen part is the exam's"
    )
    case_end = gen.tokenizer.decode(exam[len(prefix) : line.answer_start])
    assert rows[0]["description"][-40:] in case_end, (
        "the case sits after the frozen part"
    )
    answer = gen.tokenizer.decode(line.ids[line.answer_start : -1])
    assert answer == completion_text(rows[0]["record"]), (
        "the answer is the record, whole"
    )
    assert line.ids[-1] == gen.tokenizer.convert_tokens_to_ids(END_OF_TURN)


@pytest.mark.skipif(
    not model_cached(), reason="Qwen3.5-0.8B 4-bit not in the local cache"
)
def test_the_loss_is_cross_entropy_on_the_answer_tokens_only():
    """answer_loss equals a hand-computed loss from one plain full pass."""
    import mlx.core as mx

    from lab.trainchild import head

    gen = exam_generator()
    model, tok, template = gen.model, gen.tokenizer, gen.template
    prefix = fixed_prefix(tok, template, SHORT_PROMPT)
    ids, start = line_ids(tok, template, fill(SHORT_PROMPT, CASE), ANSWER, prefix)
    line = Line("short", ids, start)
    model.set_dtype(mx.float32)
    model.eval()

    hidden = model.language_model.model(mx.array([ids[:-1]]))
    logits = head(model, hidden)[0].astype(mx.float32)  # position i predicts ids[i + 1]
    total = 0.0
    for position in range(start - 1, len(ids) - 1):
        row = logits[position]
        total += float(mx.logsumexp(row) - row[ids[position + 1]])
    by_hand = total / (len(ids) - start)

    assert abs(float(answer_loss(model, line, 0, None)) - by_hand) < 1e-4
    loss, _ = step_grads(model, line, FrozenLayers(model, prefix))
    assert abs(float(loss) - by_hand) < 1e-3, "the two-part step reports the same loss"


@pytest.mark.skipif(
    not model_cached(), reason="Qwen3.5-0.8B 4-bit not in the local cache"
)
def test_a_saved_copy_loads_into_the_scorer_whole(tmp_path):
    """mlx-lm loads adapters leniently: every saved weight must land in the scorer's model."""
    import mlx.core as mx
    from mlx.utils import tree_flatten

    from lab.bakeoff import CONFIG_FILE, MlxGenerator, load_registry
    from lab.trainchild import adapter_config, save_adapter

    trained = exam_generator().model
    add_lora(trained, layers=6, rank=8, scale=20.0, dropout=0.0)
    mx.random.seed(1)
    for _, module in trained.named_modules():
        if hasattr(module, "lora_b"):
            module.lora_b = mx.random.normal(module.lora_b.shape) * 0.01
    save_adapter(trained, tmp_path / "adapters.safetensors")
    (tmp_path / CONFIG_FILE).write_text(json.dumps(adapter_config(6, 8, 20.0, 0.0)))
    saved = mx.load(str(tmp_path / "adapters.safetensors"))

    scorer = MlxGenerator(
        load_registry().get_entry("qwen3.5-0.8b"), adapter_path=str(tmp_path)
    )
    scorer.load()
    loaded = dict(tree_flatten(scorer.model.parameters()))
    assert saved and set(saved) <= set(loaded), (
        "a saved weight has no place in the scorer"
    )
    for name, value in saved.items():
        assert mx.array_equal(loaded[name], value), name
