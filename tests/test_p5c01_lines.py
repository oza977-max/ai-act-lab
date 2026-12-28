"""P5-C01: one render call, training lines and the token contract (ADR-024).

TC-R2-TD-7-01 and TC-R2-TD-7-02 (the instruction fingerprint), plus the unit
behaviour of render_chat, runner_token_ids and line_ids with a stand-in tokenizer.
"""

import json

import pytest
from conftest import ROOT

from lab import examples, prompt
from lab.bakeoff import BAKEOFF_PROMPT, MlxGenerator
from lab.trainchild import LineError, fixed_prefix, line_ids

FIXTURES = ROOT / "tests" / "fixtures" / "training" / "fixture-examples.jsonl"


class FakeTokenizer:
    """Characters as tokens: enough to test where boundaries fall."""

    bos_token = None

    def __init__(self):
        self.calls = []

    def apply_chat_template(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        return f"<u>{messages[0]['content']}</u><a>"

    def encode(self, text, add_special_tokens=True):
        return ([0] if add_special_tokens and self.bos_token else []) + [
            ord(c) for c in text
        ]

    def convert_tokens_to_ids(self, token):
        return {"<|im_end|>": 1}[token]


def test_render_chat_is_one_user_turn_with_the_generation_prompt():
    tok = FakeTokenizer()
    out = prompt.render_chat(tok, "hello", {"enable_thinking": False})
    assert out == "<u>hello</u><a>"
    messages, kwargs = tok.calls[0]
    assert messages == [{"role": "user", "content": "hello"}]
    assert kwargs == {
        "add_generation_prompt": True,
        "tokenize": False,
        "enable_thinking": False,
    }


def test_runner_renders_through_render_chat():
    gen = MlxGenerator.__new__(MlxGenerator)
    gen.tokenizer, gen.template = FakeTokenizer(), {"enable_thinking": False}
    assert gen.render("case") == prompt.render_chat(gen.tokenizer, "case", gen.template)


def test_runner_token_ids_follow_the_generators_bos_rule():
    tok = FakeTokenizer()
    assert prompt.runner_token_ids(tok, "ab") == [97, 98]
    tok.bos_token = "<s>"
    assert prompt.runner_token_ids(tok, "ab") == [0, 97, 98]
    assert prompt.runner_token_ids(tok, "<s>ab")[:3] == [ord("<"), ord("s"), ord(">")]


def test_line_ids_are_the_runner_tokens_then_answer_then_end_of_turn():
    tok = FakeTokenizer()
    ids, answer_start = line_ids(tok, {}, "Q", '{"t": 1}')
    runner = prompt.runner_token_ids(tok, prompt.render_chat(tok, "Q", {}))
    assert ids[:answer_start] == runner
    assert ids[answer_start:] == [ord(c) for c in '{"t": 1}'] + [1]


def test_fixed_prefix_stops_before_the_case():
    tok = FakeTokenizer()
    text = "Rules.\n<<<CASE\n{case_description}\nCASE>>>\nAnswer."
    prefix = fixed_prefix(tok, {}, text)
    assert "".join(map(chr, prefix)) == "<u>Rules.\n<<<CASE\n"


def test_a_line_that_does_not_start_with_the_prefix_is_refused():
    tok = FakeTokenizer()
    with pytest.raises(LineError, match="does not begin with the exam instructions"):
        line_ids(tok, {}, "Other text", '{"t": 1}', prefix=[ord(c) for c in "<u>Rules"])


# ---------- training lines (examples.build_lines, examples.check_lines) ----------


def test_fixture_examples_load_and_are_fixture_only():
    rows = examples.load_examples(FIXTURES)
    assert len(rows) == 12
    assert all(r["fixture_only"] and r["id"].startswith("FX-") for r in rows)


def test_build_lines_writes_prompt_and_completion(tmp_path):
    rows = examples.load_examples(FIXTURES)
    text = BAKEOFF_PROMPT.read_text(encoding="utf-8")
    hashes = examples.build_lines(rows, text, tmp_path, valid_ids={"FX-11", "FX-12"})
    train = [json.loads(l) for l in (tmp_path / "train.jsonl").read_text().splitlines()]
    valid = [json.loads(l) for l in (tmp_path / "valid.jsonl").read_text().splitlines()]
    assert [l["id"] for l in valid] == ["FX-11", "FX-12"] and len(train) == 10
    first = rows[0]
    assert train[0]["prompt"] == prompt.fill(text, first["description"])
    assert json.loads(train[0]["completion"]) == first["record"]
    assert set(hashes) == {"train", "valid"} and all(
        len(h) == 64 for h in hashes.values()
    )


def test_tc_r2_td_7_01_every_line_carries_the_exam_instructions(tmp_path):
    rows = examples.load_examples(FIXTURES)
    text = BAKEOFF_PROMPT.read_text(encoding="utf-8")
    examples.build_lines(rows, text, tmp_path, valid_ids={"FX-12"})
    for name in ("train.jsonl", "valid.jsonl"):
        assert examples.check_lines(tmp_path / name, text) == []


def test_tc_r2_td_7_02_a_line_from_an_edited_prompt_is_caught(tmp_path):
    rows = examples.load_examples(FIXTURES)
    text = BAKEOFF_PROMPT.read_text(encoding="utf-8")
    examples.build_lines(rows, text, tmp_path, valid_ids=set())
    path = tmp_path / "train.jsonl"
    lines = path.read_text().splitlines()
    third = json.loads(lines[2])
    assert " label " in third["prompt"]
    third["prompt"] = third["prompt"].replace(" label ", " lable ", 1)
    lines[2] = json.dumps(third, ensure_ascii=False)
    path.write_text("\n".join(lines) + "\n")
    problems = examples.check_lines(path, text)
    assert problems and "line 3" in problems[0] and "fingerprint" in problems[0]
    assert not any("line 1" in p or "line 2" in p for p in problems)


def test_a_fixture_with_an_invalid_record_is_refused(tmp_path):
    bad = json.loads(FIXTURES.read_text().splitlines()[0])
    bad["record"]["tier"] = "very-high"
    path = tmp_path / "bad.jsonl"
    path.write_text(json.dumps(bad) + "\n")
    with pytest.raises(examples.ExampleError, match="FX-01.*tier"):
        examples.load_examples(path)


# ---------- training order and the length ceiling ----------

from itertools import islice

from lab.trainchild import Line, read_lines, step_order


def _lines(*learning):
    return [
        Line(f"L{i}", list(range(10 + n + 1)), 10 + n // 2)
        for i, n in enumerate(learning)
    ]


def test_memory_test_order_takes_the_longest_learning_parts_first():
    lines = _lines(3, 9, 5)
    assert [
        l.id for l in islice(step_order(lines, 10, "longest-learning-first", 1), 4)
    ] == ["L1", "L2", "L0", "L1"]


def test_shuffle_order_visits_every_line_once_per_epoch():
    lines = _lines(*range(10))
    first = list(islice(step_order(lines, 10, "shuffle", 2612), 10))
    assert sorted(l.id for l in first) == sorted(l.id for l in lines)


def test_a_line_above_the_ceiling_is_refused_not_cut(tmp_path):
    tok = FakeTokenizer()
    path = tmp_path / "train.jsonl"
    path.write_text(
        json.dumps({"id": "FX-01", "prompt": "Q" * 50, "completion": "{}"}) + "\n"
    )
    with pytest.raises(LineError, match="above the 40-token ceiling"):
        read_lines(path, tok, {}, [], max_tokens=40)


# ---------- the guide to reading a run (TC-R2-LG-4-01, TC-R2-LG-4-02) ----------

import re

from conftest import ROOT

GUIDE = ROOT / "docs" / "learning" / "033-reading-a-training-run.md"


def test_tc_r2_lg_4_01_the_guide_covers_reading_a_run():
    text = GUIDE.read_text(encoding="utf-8")
    for heading in (
        "### The loss lines",
        "### The memory figures to watch",
        "## When to stop a run",
        "## Check questions",
    ):
        assert heading in text
    assert text.count("Your answer:") >= 2, (
        "check questions leave room for the owner's answers"
    )
    assert "Do not stop" in text and "stopped-memory" in text


def test_tc_r2_lg_4_02_the_only_memory_limit_in_the_guide_is_6_5_gb():
    text = GUIDE.read_text(encoding="utf-8")
    assert "6.5 GB" in text
    limits = re.findall(
        r"([\d.]+) GB[^.\n]{0,40}\blimit|\blimit[^.\n]{0,40}?([\d.]+) GB", text
    )
    assert limits and {a or b for a, b in limits} == {"6.5"}
    assert "above 6.5 GB" in text
