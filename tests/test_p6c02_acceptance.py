"""P6-C02 acceptance: the owner's spot-check of each batch (R2-TD-10, ADR-016)."""

import csv
import json

import pytest
from p6_batches import example, fake_lengths, make_root, record, text, write_batch

from lab import examples


@pytest.fixture
def root(tmp_path):
    root = make_root(tmp_path)
    write_batch(root, [example(n) for n in range(1, 101)])
    return root


def run(root, *argv):
    return examples.main(
        [argv[0], "--batch", "1", *argv[1:]], root=root, lengths=fake_lengths
    )


def folder(root):
    return root / "data" / "train" / "spotcheck"


def state(root):
    return json.loads((folder(root) / "batch-01.json").read_text(encoding="utf-8"))


def sheet(root, round_=1):
    name = "batch-01.csv" if round_ == 1 else f"batch-01.round-{round_}.csv"
    return folder(root) / name


def rows(root, round_=1):
    with sheet(root, round_).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def fill(root, wrong=0, round_=1):
    """The owner's verdicts: the first `wrong` lines wrong, the rest right."""
    filled = rows(root, round_)
    for n, row in enumerate(filled):
        row["verdict"] = "wrong" if n < wrong else "right"
        row["cause"] = "It decides about people." if n < wrong else ""
    with sheet(root, round_).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(filled[0]))
        writer.writeheader()
        writer.writerows(filled)
    return [r["id"] for r in filled]


def batch_file(root):
    return root / "data" / "train" / "batches" / "batch-01.jsonl"


def correct(root, *idents):
    """What Claude does after a wrong verdict: change that line's answer in place."""
    lines = [json.loads(line) for line in batch_file(root).read_text().splitlines()]
    for row in lines:
        if row["id"] in idents:
            row["record"] = record(reason="The tool only sorts parcels.")
    write_batch(root, lines)


def rewrite(root, start):
    write_batch(root, [example(n) for n in range(start, start + 100)])


# ---------- the draw (TC-R2-TD-10-04) ----------


def test_ten_are_drawn_and_can_be_drawn_again(root, capsys):
    assert run(root, "sample") == 0
    out = capsys.readouterr().out
    assert "batch-01.csv" in out and "2101" in out
    drawn = rows(root)
    assert list(drawn[0]) == ["id", "description", "record", "verdict", "cause", "note"]
    ids = [r["id"] for r in drawn]
    assert len(set(ids)) == 10
    assert drawn[0]["description"] == text(int(ids[0][3:]))
    assert "minimal" in drawn[0]["record"] and "Art. 6" in drawn[0]["record"]
    assert "The tool affects nobody's rights." in drawn[0]["record"]
    first = state(root)["rounds"][0]
    assert first["seed"] == 2101 and first["ids"] == ids

    from lab.spotcheck import draw

    pool = [f"TD-{n:04d}" for n in range(1, 101)]
    assert draw(pool, 2101, set()) == ids
    assert draw(list(reversed(pool)), 2101, set()) == ids, "file order must not matter"


def test_a_second_draw_never_overwrites_the_owners_sheet(root, capsys):
    run(root, "sample")
    fill(root)
    before = sheet(root).read_bytes()
    assert run(root, "sample") == 1
    assert "already" in capsys.readouterr().err
    assert sheet(root).read_bytes() == before


def test_an_unfinished_batch_cannot_be_sampled(root, capsys):
    write_batch(root, [example(n) for n in range(1, 100)])
    assert run(root, "sample") == 1
    assert "99" in capsys.readouterr().err and not folder(root).exists()


# ---------- the verdicts ----------


def test_none_wrong_is_accepted(root, capsys):
    run(root, "sample")
    fill(root)
    assert run(root, "spotcheck") == 0
    assert "accepted" in capsys.readouterr().out
    assert state(root)["status"] == "accepted"
    assert run(root, "spotcheck") == 1, "a finished check is not run twice"
    assert "accepted" in capsys.readouterr().err


def test_one_wrong_is_corrected_then_accepted(root, capsys):
    """TC-R2-TD-10-01."""
    run(root, "sample")
    ids = fill(root, wrong=1)
    assert run(root, "spotcheck") == 1
    assert ids[0] in capsys.readouterr().out
    assert state(root)["status"] == "correcting"
    assert run(root, "spotcheck") == 1, "not corrected yet"
    assert "not changed" in capsys.readouterr().err
    correct(root, ids[0])
    assert run(root, "spotcheck") == 0
    found = state(root)
    assert found["status"] == "accepted" and len(found["rounds"]) == 1
    assert found["rounds"][0]["ids"] == ids
    assert [v["verdict"] for v in found["rounds"][0]["verdicts"]] == ["wrong"] + ["right"] * 9  # fmt: skip
    (fix,) = found["corrections"]
    assert fix["id"] == ids[0] and fix["cause"] == "It decides about people."
    assert fix["before"]["record"]["reason"] == "The tool affects nobody's rights."
    assert fix["after"]["record"]["reason"] == "The tool only sorts parcels."


def test_a_correction_may_change_nothing_else(root, capsys):
    run(root, "sample")
    ids = fill(root, wrong=1)
    run(root, "spotcheck")
    other = next(f"TD-{n:04d}" for n in range(1, 101) if f"TD-{n:04d}" not in ids)
    correct(root, ids[0], other)
    assert run(root, "spotcheck") == 1
    assert "other lines" in capsys.readouterr().err
    assert state(root)["status"] == "correcting"


def test_a_correction_may_not_touch_the_description(root, capsys):
    run(root, "sample")
    ids = fill(root, wrong=1)
    run(root, "spotcheck")
    lines = [json.loads(line) for line in batch_file(root).read_text().splitlines()]
    for row in lines:
        if row["id"] == ids[0]:
            row["record"] = record(reason="The tool only sorts parcels.")
            row["description"] = text(999)
    write_batch(root, lines)
    capsys.readouterr()
    assert run(root, "spotcheck") == 1
    assert "not description" in capsys.readouterr().err
    assert state(root)["status"] == "correcting"


def test_a_correction_must_still_pass_the_checks(root, capsys):
    run(root, "sample")
    ids = fill(root, wrong=1)
    run(root, "spotcheck")
    lines = [json.loads(line) for line in batch_file(root).read_text().splitlines()]
    for row in lines:
        if row["id"] == ids[0]:
            row["record"] = record(reason="")
    write_batch(root, lines)
    assert run(root, "spotcheck") == 1
    assert "99" in capsys.readouterr().err


def test_two_wrong_means_a_rewrite_and_ten_fresh_ones(root, capsys):
    """TC-R2-TD-10-02."""
    run(root, "sample")
    first = fill(root, wrong=2)
    old = batch_file(root).read_bytes()
    assert run(root, "spotcheck") == 1
    assert "rewrite" in capsys.readouterr().out
    assert state(root)["status"] == "rewrite"
    assert not batch_file(root).exists()
    rejected = batch_file(root).with_name("batch-01.rejected-1.jsonl")
    assert rejected.read_bytes() == old

    batch_file(root).write_bytes(old)
    assert run(root, "sample", "--fix", "x") == 1, "the old batch is not a rewrite"
    assert "rejected" in capsys.readouterr().err
    rewrite(root, 101)
    assert run(root, "sample") == 1
    assert "--fix" in capsys.readouterr().err
    assert run(root, "sample", "--fix", "Queue tools were labelled minimal.") == 0
    second = [r["id"] for r in rows(root, 2)]
    assert len(set(second)) == 10 and not set(second) & set(first)
    fill(root, round_=2)
    assert run(root, "spotcheck") == 0
    found = state(root)
    assert found["status"] == "accepted"
    assert found["rounds"][1]["fix"] == "Queue tools were labelled minimal."
    assert found["rounds"][1]["seed"] == 2201
    assert found["rounds"][0]["wrong"] == 2, "the first verdicts stay on record"
    assert len(rows(root)) == 10, "and so does the first sheet"


def fail_twice(root):
    run(root, "sample")
    fill(root, wrong=2)
    run(root, "spotcheck")
    rewrite(root, 101)
    run(root, "sample", "--fix", "First cause.")
    ids = fill(root, wrong=3, round_=2)
    assert run(root, "spotcheck") == 1
    return ids


def test_a_second_failure_stops_the_writing(root, capsys):
    """TC-R2-TD-10-03."""
    fail_twice(root)
    assert "stopped" in capsys.readouterr().out
    assert state(root)["status"] == "stopped"
    for command in (["check"], ["sample", "--fix", "x"], ["spotcheck"]):
        assert run(root, *command) == 1
        assert "owner" in capsys.readouterr().err
    write_batch(root, [example(n, batch=2) for n in range(301, 401)], batch=2)
    for command in ("check", "sample"):
        argv = [command, "--batch", "2"]
        assert examples.main(argv, root=root, lengths=fake_lengths) == 1
        assert "batch 01" in capsys.readouterr().err
    assert run(root, "spotcheck", "--decision", "rewrite") == 1
    assert "--why" in capsys.readouterr().err


def test_the_owner_may_order_another_rewrite(root):
    fail_twice(root)
    why = "Try once more with shorter cases."
    assert run(root, "spotcheck", "--decision", "rewrite", "--why", why) == 1
    found = state(root)
    assert found["status"] == "rewrite"
    assert found["owner_decisions"][0]["decision"] == "rewrite"
    assert found["owner_decisions"][0]["why"] == why
    assert batch_file(root).with_name("batch-01.rejected-2.jsonl").is_file()
    rewrite(root, 201)
    assert run(root, "sample", "--fix", "Second cause.") == 0
    fill(root, wrong=2, round_=3)
    assert run(root, "spotcheck") == 1
    assert state(root)["status"] == "stopped", "each further failure stops again"


def test_the_owner_may_accept_once_the_wrong_ones_are_corrected(root, capsys):
    ids = fail_twice(root)
    run(root, "spotcheck", "--decision", "accept", "--why", "Close calls, now fixed.")
    assert state(root)["status"] == "correcting"
    correct(root, *ids[:2])
    capsys.readouterr()
    assert run(root, "spotcheck") == 1
    assert ids[2] in capsys.readouterr().err
    correct(root, *ids[:3])
    assert run(root, "spotcheck") == 0
    assert [c["id"] for c in state(root)["corrections"]] == ids[:3]


def test_a_decision_is_only_for_a_stopped_batch(root, capsys):
    run(root, "sample")
    argv = ["spotcheck", "--decision", "accept", "--why", "Looks fine."]
    assert run(root, *argv) == 1
    assert "stopped" in capsys.readouterr().err
    assert state(root)["status"] == "sampled"


# ---------- stopped halfway ----------


def crash_on_save(root, monkeypatch, *argv):
    """Run the command with the computer stopping just before the last save."""
    from lab import spotcheck

    save, calls = spotcheck._save, []

    def stop(root, state):
        calls.append(1)
        if state["status"] in argv[0]:
            raise KeyboardInterrupt
        save(root, state)

    with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
        m.setattr(spotcheck, "_save", stop)
        run(root, *argv[1:])
    assert calls


def test_a_draw_stopped_halfway_goes_on(root, monkeypatch):
    crash_on_save(root, monkeypatch, ["sampled"], "sample")
    assert sheet(root).is_file()
    assert run(root, "sample") == 0
    fill(root)
    assert run(root, "spotcheck") == 0


def test_a_sheet_nobody_recorded_is_kept_if_it_was_written_in(
    root, monkeypatch, capsys
):
    crash_on_save(root, monkeypatch, ["sampled"], "sample")
    fill(root)
    before = sheet(root).read_bytes()
    assert run(root, "sample") == 1
    assert "rename" in capsys.readouterr().err and sheet(root).read_bytes() == before


@pytest.mark.parametrize("moved", ["nothing", "batch"])
@pytest.mark.parametrize("second_failure", [False, True])
def test_a_rejection_stopped_halfway_goes_on(root, monkeypatch, moved, second_failure):
    from pathlib import Path

    if second_failure:
        fail_twice(root)
        argv = ["spotcheck", "--decision", "rewrite", "--why", "Again."]
    else:
        run(root, "sample")
        fill(root, wrong=2)
        argv = ["spotcheck"]
    rename = Path.rename

    def stop(path, target):
        if moved == "nothing" or path.suffix == ".md":
            raise KeyboardInterrupt
        return rename(path, target)

    with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
        m.setattr(Path, "rename", stop)
        run(root, *argv)
    assert run(root, "spotcheck") == 1  # any command finishes the move
    n = 2 if second_failure else 1
    for suffix in ("jsonl", "report.md"):
        assert batch_file(root).with_name(f"batch-01.rejected-{n}.{suffix}").is_file()
    assert not batch_file(root).exists()
    rewrite(root, 201)
    assert run(root, "sample", "--fix", "The cause.") == 0
    fill(root, round_=n + 1)
    assert run(root, "spotcheck") == 0
    assert "to_correct" not in state(root) and "others_sha256" not in state(root)


def test_batches_are_settled_in_order(root, capsys):
    write_batch(root, [example(n, batch=2) for n in range(301, 401)], batch=2)
    argv = ["sample", "--batch", "2"]
    for _ in range(2):  # before batch 1 is drawn, and before it is accepted
        assert examples.main(argv, root=root, lengths=fake_lengths) == 1
        assert "batch 01" in capsys.readouterr().err
        run(root, "sample")
        capsys.readouterr()
    fill(root)
    run(root, "spotcheck")
    assert examples.main(argv, root=root, lengths=fake_lengths) == 0


def test_a_removed_line_with_the_same_id_is_not_taken_for_the_kept_one(root):
    run(root, "sample")
    ident = rows(root)[0]["id"]
    sheet(root).unlink()
    (folder(root) / "batch-01.json").unlink()
    good = batch_file(root).read_text(encoding="utf-8")
    line = next(x for x in good.split("\n") if f'"{ident}"' in x)
    broken = line.replace("{", '{"batch": 1, ', 1)  # a repeated key: never usable
    batch_file(root).write_text(broken + "\n" + good, encoding="utf-8")
    run(root, "sample")
    fill(root, wrong=1)
    run(root, "spotcheck")
    text_ = batch_file(root).read_text(encoding="utf-8").split("\n")
    where = max(n for n, x in enumerate(text_) if f'"{ident}"' in x)
    row = json.loads(text_[where])
    row["record"] = record(reason="The tool only sorts parcels.")
    text_[where] = json.dumps(row, ensure_ascii=False)
    batch_file(root).write_text("\n".join(text_), encoding="utf-8")
    assert run(root, "spotcheck") == 0


# ---------- refusals ----------


def test_spotcheck_before_sampling_says_what_to_run(root, capsys):
    assert run(root, "spotcheck") == 1
    assert "sample" in capsys.readouterr().err


@pytest.mark.parametrize(
    "column, value, words",
    [
        ("verdict", "", "no verdict"),
        ("verdict", "maybe", "right or wrong"),
        ("verdict", "wrong", "cause"),
        ("description", "Something else.", "changed"),
        ("record", "minimal", "changed"),
        ("id", "TD-0999", "TD-0999"),
    ],
)
def test_a_sheet_that_cannot_be_trusted_is_refused(root, capsys, column, value, words):
    run(root, "sample")
    fill(root)
    changed = rows(root)
    changed[3][column] = value
    with sheet(root).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(changed[0]))
        writer.writeheader()
        writer.writerows(changed)
    assert run(root, "spotcheck") == 1
    assert words in capsys.readouterr().err
    assert state(root)["status"] == "sampled"


def test_a_missing_or_repeated_row_is_refused(root, capsys):
    run(root, "sample")
    fill(root)
    filled = rows(root)
    for body in (filled[:-1], [*filled, filled[-1]]):
        with sheet(root).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(filled[0]))
            writer.writeheader()
            writer.writerows(body)
        assert run(root, "spotcheck") == 1
        assert f"it has {len(body)} rows" in capsys.readouterr().err


def test_a_batch_changed_after_sampling_is_refused(root, capsys):
    run(root, "sample")
    ids = fill(root)
    correct(root, ids[0])
    assert run(root, "spotcheck") == 1
    assert "changed since" in capsys.readouterr().err


# ---------- realistic fixture (TDD-3: a sheet saved by a spreadsheet) ----------


def test_a_sheet_saved_back_by_a_spreadsheet_is_read(tmp_path):
    root = make_root(tmp_path)
    odd = "=SUM of the buyer’s “points” ranks people, naïvely. " + text(1)
    write_batch(
        root,
        [example(n, description=f"{odd} {text(n, 60)}") for n in range(1, 2)]
        + [example(n) for n in range(2, 101)],
    )
    import lab.spotcheck as sc

    original = sc.seed_for
    seed = next(
        s for s in range(9999)
        if "TD-0001" in sc.draw([f"TD-{n:04d}" for n in range(1, 101)], s, set())
    )  # fmt: skip
    sc.seed_for = lambda batch, round_: seed
    try:
        run(root, "sample")
    finally:
        sc.seed_for = original
    saved = rows(root)
    assert any(r["description"].startswith("'=SUM") for r in saved), "no live formula"
    for row in saved:
        row["verdict"] = " Right "
    saved[2].update(verdict="Wrong ", cause=" It scores people. ")
    with sheet(root).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\r\n")
        writer.writerow([*saved[0], "", ""])
        writer.writerows([*r.values(), "", ""] for r in saved)
        writer.writerow([""] * 8)
    assert run(root, "spotcheck") == 1
    found = state(root)
    assert found["status"] == "correcting"
    assert found["rounds"][0]["verdicts"][2]["cause"] == "It scores people."
