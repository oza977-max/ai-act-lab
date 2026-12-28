"""P5-C02: reusing the frozen layers' work must not change what a step computes.

The reference is the plain full pass of the P5-C01 gradient test. Everything runs in
32-bit numbers, where rounding is too small to hide a real difference.

Skipped automatically when Qwen3.5-0.8B is not in the local cache.
"""

import json

import pytest
from test_p1c02_smoke_acceptance import model_cached
from test_p5c01_gradient import (
    ANSWER,
    CASE,
    SHORT_PROMPT,
    exam_generator,
    flat,
    full_pass_grads,
)

from lab.prompt import fill
from lab.trainchild import (
    FrozenLayers,
    Line,
    add_lora,
    answer_loss,
    first_trained_layer,
    fixed_prefix,
    line_ids,
    step_grads,
    validation_loss,
)

pytestmark = pytest.mark.skipif(
    not model_cached(), reason="Qwen3.5-0.8B 4-bit not in the local cache"
)
LAYERS = 6
LONG_CASE = (
    "Müller & Søn, a fictional staffing firm, ranks 1,200 applicants a week with a "
    "scoring tool; a recruiter sees only the top 5 %. The tool also reads CV photos."
)


def nudge(model, seed: int) -> None:
    """Give every adapter weight a new non-zero value, as a training step would."""
    import mlx.core as mx

    mx.random.seed(seed)
    for _, module in model.named_modules():
        if hasattr(module, "lora_b"):
            module.lora_b = mx.random.normal(module.lora_b.shape) * 0.01


@pytest.fixture(scope="module")
def ready():
    """The real model in 32-bit with a 6-layer adapter, the prefix, and two lines."""
    import mlx.core as mx

    gen = exam_generator()
    model, tok, template = gen.model, gen.tokenizer, gen.template
    prefix = fixed_prefix(tok, template, SHORT_PROMPT)
    lines = []
    for name, case, answer in (
        ("short", CASE, ANSWER),
        ("long", LONG_CASE, json.dumps({"tier": "high-risk", "reason": "It ranks."})),
    ):
        ids, start = line_ids(tok, template, fill(SHORT_PROMPT, case), answer, prefix)
        lines.append(Line(name, ids, start))
    add_lora(model, layers=LAYERS, rank=8, scale=20.0, dropout=0.0)
    model.set_dtype(mx.float32)
    nudge(model, 0)
    return model, prefix, lines


def assert_same(ours, reference):
    import mlx.core as mx

    (loss_a, grads_a), (loss_b, grads_b) = ours, reference
    a, b = flat(grads_a), flat(grads_b)
    size = float(mx.sqrt((b * b).sum()))
    relative = float(mx.sqrt(((a - b) ** 2).sum())) / size
    assert size > 0, "the reference gradients must not be zero"
    assert abs(float(loss_a) - float(loss_b)) < 1e-4
    assert relative < 1e-3, relative


def test_gradients_equal_the_full_pass_and_stored_work_is_never_changed(ready):
    """Lines of different lengths, interleaved: the first line again gives the same answer."""
    model, prefix, (short, long) = ready
    frozen = FrozenLayers(model, prefix)
    for line in (short, long, short):
        assert_same(
            step_grads(model, line, frozen), full_pass_grads(model, line, len(prefix))
        )


def test_a_changed_adapter_is_seen_by_the_next_step(ready):
    """Only frozen work is reused: after an update the step still equals the full pass."""
    model, prefix, (short, _) = ready
    frozen = FrozenLayers(model, prefix)
    before, _ = step_grads(model, short, frozen)
    before = float(before)
    nudge(model, 7)
    after = step_grads(model, short, frozen)
    assert abs(float(after[0]) - before) > 1e-4, "the nudge must change the loss"
    assert_same(after, full_pass_grads(model, short, len(prefix)))


def test_validation_equals_the_full_pass_line_by_line(ready):
    model, prefix, lines = ready
    frozen = FrozenLayers(model, prefix)
    model.eval()
    by_hand = [float(answer_loss(model, line, 0, None)) for line in lines]
    assert abs(by_hand[0] - by_hand[1]) > 1e-3, "the two lines must differ"
    got = validation_loss(model, lines, frozen)
    assert abs(got - sum(by_hand) / len(by_hand)) < 1e-4
    assert model.training, "validation leaves the model ready to train"


def test_the_split_is_read_from_the_model(ready):
    """A trainable layer is never treated as frozen, whatever the settings say."""
    model, prefix, _ = ready
    total = len(model.language_model.model.layers)
    assert first_trained_layer(model) == total - LAYERS
    assert FrozenLayers(model, prefix).reused == total - LAYERS

    layer = model.language_model.model.layers[3]
    layer.input_layernorm.unfreeze()
    try:
        assert first_trained_layer(model) == 3
    finally:
        layer.input_layernorm.freeze()

    model.language_model.model.embed_tokens.unfreeze()
    try:
        with pytest.raises(ValueError, match="below the layers"):
            first_trained_layer(model)
    finally:
        model.language_model.model.embed_tokens.freeze()


@pytest.mark.parametrize("trained", [4, 1])
def test_the_memory_fallbacks_equal_the_full_pass_too(ready, trained):
    """4 layers and 1 layer are the agreed fallbacks; the split moves, the answer must not."""
    model, prefix, lines = ready
    layers = model.language_model.model.layers
    newly_frozen = layers[len(layers) - LAYERS : len(layers) - trained]
    for layer in newly_frozen:
        layer.freeze()
    try:
        frozen = FrozenLayers(model, prefix)
        assert frozen.reused == len(layers) - trained
        for line in lines:
            assert_same(
                step_grads(model, line, frozen),
                full_pass_grads(model, line, len(prefix)),
            )
    finally:
        for layer in newly_frozen:
            layer.unfreeze(keys=["lora_a", "lora_b"])


def test_dropout_never_touches_the_instructions_or_validation(ready):
    """Dropout belongs to learning only: reading and validating must give one fixed answer."""
    import mlx.core as mx
    from mlx import nn

    model, prefix, (short, _) = ready
    lora = [m for _, m in model.named_modules() if hasattr(m, "lora_b")]
    before = [m.dropout for m in lora]
    for m in lora:
        m.dropout = nn.Dropout(0.5)
    try:
        frozen = FrozenLayers(model, prefix)
        model.train()  # as a step leaves it
        first = [c.state[:2] for c in frozen.instructions()]
        model.train()
        second = [c.state[:2] for c in frozen.instructions()]
        for a, b in zip(first, second, strict=True):
            for x, y in zip(a, b, strict=True):
                for p, q in zip(
                    x if isinstance(x, list) else [x], y if isinstance(y, list) else [y]
                ):
                    assert p is q is None or mx.array_equal(p, q)
        model.train()
        assert validation_loss(model, [short], frozen) == validation_loss(
            model, [short], frozen
        )
        noisy = {float(step_grads(model, short, frozen)[0]) for _ in range(3)}
        assert len(noisy) > 1, "dropout must act while learning"
    finally:
        for m, dropout in zip(lora, before, strict=True):
            m.dropout = dropout


def test_the_real_child_trains_validates_and_saves_with_reuse(tmp_path, capsys):
    """`trainchild.train` itself, on the real model: the wiring the runs depend on."""
    import mlx.core as mx

    from lab.trainchild import train

    prompt_file = tmp_path / "prompt.txt"
    prompt_file.write_text(SHORT_PROMPT, encoding="utf-8")
    rows = [
        {"id": str(n), "prompt": fill(SHORT_PROMPT, case), "completion": ANSWER}
        for n, case in enumerate((CASE, LONG_CASE))
    ]
    for name in ("train", "valid"):
        (tmp_path / f"{name}.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8"
        )
    old_limit = mx.set_cache_limit(0)
    try:
        train(
            {
                "model": "qwen3.5-0.8b",
                "seed": 2612,
                "cache_limit_gb": 0.25,
                "prompt_file": str(prompt_file),
                "max_tokens": 5376,
                "train": str(tmp_path / "train.jsonl"),
                "valid": str(tmp_path / "valid.jsonl"),
                "layers": LAYERS,
                "rank": 8,
                "scale": 20.0,
                "dropout": 0.0,
                "adapter_dir": str(tmp_path / "adapters"),
                "learning_rate": 1e-4,
                "order": "shuffle",
                "steps": 4,
                "val_every": 2,
                "save_every": 4,
            }
        )
    finally:
        mx.set_cache_limit(old_limit)
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert events[0]["event"] == "loaded" and events[0]["reused_layers"] == 18
    steps = [e for e in events if "step" in e and "event" not in e]
    checks = [e["val_loss"] for e in steps if "val_loss" in e]
    assert len(steps) == 4 and len(checks) == 2
    assert checks[1] < checks[0], "learning these two lines must show in validation"
    assert (tmp_path / "adapters" / "0000004_adapters.safetensors").is_file()
    assert events[-1] == {"event": "done"}
