"""P6-C01 acceptance: `examples check` on a batch, end to end (ADR-014, ADR-016)."""

from p6_batches import (
    edited,
    example,
    fake_lengths,
    make_root,
    record,
    review,
    text,
    write_batch,
)  # fmt: skip

from lab import examples


def check(root, batch=1, lengths=fake_lengths):
    return examples.main(["check", "--batch", str(batch)], root=root, lengths=lengths)


def report(root, batch=1):
    path = root / "data" / "train" / "batches" / f"batch-{batch:02d}.report.md"
    return path.read_text(encoding="utf-8")


def test_a_batch_is_filtered_counted_and_reported(tmp_path, capsys):
    """TC-R2-TD-9-02: 106 written, 3 malformed, 2 near-copies, 1 dated, 100 kept."""
    root = make_root(tmp_path, [("GC-001", text("gold-one")), ("GC-002", text("two"))])
    good = [example(n) for n in range(1, 101)]
    bad = [
        example(101, record=record(reason="")),
        example(102, sector="farming"),
        "{not json",
        example(104, description=edited(good[0]["description"], 3)),
        example(105, description=edited(text("two"), 3)),
        example(106, record=record(reason="It applies from 2 August 2026.")),
    ]
    write_batch(root, good + bad)
    assert check(root) == 0
    out, text_ = capsys.readouterr().out, report(root)
    assert "written 106; kept 100" in out
    for line in (
        "| malformed | 3 |", "| near-copy | 2 |", "| date | 1 |", "| length | 0 |",
        "| review-without-article | 0 |", "Written: 106", "Kept: 100",
    ):  # fmt: skip
        assert line in text_, line
    assert "TD-0104" in text_ and "TD-0001" in text_ and "GC-002" in text_
    assert "date found: 2 August 2026" in text_
    assert "Closest exam pair among the kept" in text_ and "0.5" in text_
    assert "100 of 500; not complete" in text_
    assert text("two")[:40] not in text_ + out, "exam text must never be shown"


def test_an_unfinished_batch_says_how_many_to_write(tmp_path, capsys):
    root = make_root(tmp_path)
    write_batch(root, [example(n) for n in range(1, 99)] + [example(99, record=review(articles=[]), group="needs-human-review")])  # fmt: skip
    assert check(root) == 1
    assert "write 2 more" in capsys.readouterr().out
    assert "no article in play" in report(root)


def test_check_leaves_the_batch_alone_and_repeats_exactly(tmp_path):
    root = make_root(tmp_path)
    write_batch(root, [example(1), example(1), example(2)])
    path = root / "data" / "train" / "batches" / "batch-01.jsonl"
    before = path.read_bytes()
    check(root)
    first = report(root)
    check(root)
    assert path.read_bytes() == before and report(root) == first


def test_a_missing_batch_is_a_clear_refusal(tmp_path, capsys):
    root = make_root(tmp_path)
    assert check(root) == 1
    assert "batch-01.jsonl" in capsys.readouterr().err
    write_batch(root, [example(101, batch=2)], batch=2)
    assert check(root, 2) == 1
    assert "batch-01.jsonl" in capsys.readouterr().err


def test_the_real_tokenizer_measures_what_training_sees(tmp_path):
    """The default measure equals the training child's own reading of the built lines."""
    from lab.bakeoff import BAKEOFF_PROMPT
    from lab.trainchild import read_lines

    rows = [
        example(1),
        example(2, description=text(3) + " The buyer’s “helper” — naïvely."),
    ]
    root = make_root(tmp_path)
    write_batch(root, rows)
    assert check(root, lengths=None) == 1, "two kept is not a finished batch"
    prompt_text = BAKEOFF_PROMPT.read_text(encoding="utf-8")
    examples.build_lines(rows, prompt_text, tmp_path / "lines", set())
    tokenizer, template, _, prefix = examples._exam_tokenizer()
    lines = read_lines(
        tmp_path / "lines" / "train.jsonl", tokenizer, template, prefix, 5376
    )
    trained_on = [(len(l.ids), l.learning_tokens(len(prefix))) for l in lines]
    assert examples.line_lengths(rows) == trained_on
    for row, (_, learning) in zip(rows, trained_on, strict=True):
        assert f"| {row['id']} | {learning} |" in report(root)
