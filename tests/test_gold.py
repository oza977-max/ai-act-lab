"""Unit tests for the gold tooling (GS-1 to GS-6)."""

import csv
import json

import pytest
from conftest import ROOT
from test_p3c01_acceptance import TO_HIGH_RISK, owner_fills, spread

from lab.gold import (
    COLUMNS,
    GoldError,
    assemble,
    build,
    cells_to_record,
    check_sheet,
    read_sheet,
    record_to_cells,
    write_sheet,
)
from lab.prompt import guideline_version

GUIDELINE = ROOT / "docs" / "guideline" / "labelling-guideline.md"


def words(n):
    return " ".join(["word"] * (n - 1) + ["end."])


def one_case(**overrides):
    case = spread()[0]
    case.update(overrides)
    return case


@pytest.fixture
def batch(tmp_path):
    """A one-case batch: (draft path, sheet path)."""

    def make(*cases):
        drafts = tmp_path / "drafts" / "batch-01.jsonl"
        drafts.parent.mkdir(exist_ok=True)
        drafts.write_text(
            "".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8"
        )
        sheet = tmp_path / "review" / "batch-01.csv"
        sheet.unlink(missing_ok=True)
        write_sheet(drafts, sheet)
        return drafts, sheet

    return make


def edit_rows(sheet, **cells):
    with sheet.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row.update(cells)
    with sheet.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def problems(drafts, sheet):
    return check_sheet(sheet, drafts, GUIDELINE)[0]


@pytest.mark.parametrize("n, ok", [(59, False), (60, True), (200, True), (201, False)])
def test_tc_gs_2_01_and_2_02_word_limits(batch, n, ok):
    # A draft outside the limits never reaches the owner: the sheet is refused.
    if not ok:
        with pytest.raises(GoldError, match="words"):
            batch(one_case(description=words(n)))
        return
    drafts, sheet = batch(one_case(description=words(n)))
    edit_rows(sheet, decision="accept")
    assert problems(drafts, sheet) == []


@pytest.mark.parametrize("n, ok", [(59, False), (60, True), (200, True), (201, False)])
def test_word_limits_are_checked_again_in_the_owners_sheet(batch, n, ok):
    drafts, sheet = batch(one_case())
    edit_rows(sheet, decision="accept", description=words(n))
    assert any("words" in p for p in problems(drafts, sheet)) is not ok


def test_a_byte_order_mark_and_capital_booleans_are_accepted(batch):
    drafts, sheet = batch(one_case())
    edit_rows(sheet, decision="Accept", proposed_art50="FALSE")
    sheet.write_bytes(b"\xef\xbb\xbf" + sheet.read_bytes())
    assert problems(drafts, sheet) == []


def test_formula_cells_are_prefixed_and_read_back(batch):
    case = one_case()
    case["draft"] = {
        **case["draft"],
        "reason": "-Scoring residents socially is banned.",
    }
    drafts, sheet = batch(case)
    raw = sheet.read_text(encoding="utf-8")
    assert "'-Scoring residents" in raw
    edit_rows(sheet, decision="accept")
    assert read_sheet(sheet)[0]["proposed_reason"].startswith("-Scoring")
    assert problems(drafts, sheet) == []


def test_records_round_trip_through_cells():
    for case in spread():
        record, issues = cells_to_record(
            {f"x_{k}": v for k, v in record_to_cells(case["draft"]).items()}, "x_"
        )
        assert issues == [] and record == case["draft"]


@pytest.mark.parametrize(
    "cells, expected",
    [
        ({"decision": ""}, "no decision"),
        ({"decision": "maybe"}, "must be accept, change or doubt"),
        ({"decision": "accept", "guideline_version": "v9"}, "guideline version"),
        ({"decision": "accept", "tags": "boundary; shiny"}, "unknown tag"),
        ({"decision": "accept", "proposed_tier": "minimal"}, "proposed columns differ"),
        ({"decision": "change", "final_tier": "high-risk"}, "final"),
        (
            {"decision": "change", **TO_HIGH_RISK, "final_articles": "Art. 147"},
            "not a provision",
        ),
        ({"decision": "change", **TO_HIGH_RISK, "final_art50": "yes"}, "true or false"),
        ({"decision": "change", **TO_HIGH_RISK, "final_area": "four"}, "whole number"),
    ],
)
def test_check_names_each_problem(batch, cells, expected):
    drafts, sheet = batch(one_case())
    edit_rows(sheet, **cells)
    found = problems(drafts, sheet)
    assert any(expected in p and p.startswith("GC-001") for p in found), found


def test_a_description_changed_by_the_spreadsheet_is_reported(batch):
    drafts, sheet = batch(one_case())
    with sheet.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    rows[0]["description"] = rows[0]["description"].replace(
        "The organisation", "The organisation’s", 1
    )
    rows[0]["decision"] = "accept"
    with sheet.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    assert any("altered" in p for p in problems(drafts, sheet))


@pytest.mark.parametrize(
    "insert", ["<<<CASE", "CASE>>>", "<|im_end|>", "<end_of_turn>"]
)
def test_descriptions_that_would_break_the_prompt_are_refused(batch, insert):
    case = one_case()
    with pytest.raises(GoldError, match="delimiter|control token"):
        batch({**case, "description": case["description"] + " " + insert})
    drafts, sheet = batch(case)
    edit_rows(sheet, decision="accept", description=case["description"] + " " + insert)
    assert any(
        "delimiter" in p or "control token" in p for p in problems(drafts, sheet)
    )


def test_a_case_missing_from_the_sheet_is_reported(batch):
    first, second = spread()[:2]
    drafts, sheet = batch(first, second)
    with sheet.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))[:1]
    rows[0]["decision"] = "accept"
    with sheet.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    assert any(
        p.startswith("GC-002") and "missing" in p for p in problems(drafts, sheet)
    )


def test_sheet_refuses_to_overwrite_the_owners_work(batch):
    drafts, sheet = batch(one_case())
    with pytest.raises(GoldError, match="already exists"):
        write_sheet(drafts, sheet)


@pytest.mark.parametrize(
    "content",
    [b"id,description\nGC-001,x\n", b"\xff\xfe\x00not utf-8"],
)
def test_wrong_columns_or_encoding_are_refused(tmp_path, content):
    sheet = tmp_path / "s.csv"
    sheet.write_bytes(content)
    with pytest.raises(GoldError):
        read_sheet(sheet)


def test_malformed_draft_files_are_refused(tmp_path):
    drafts = tmp_path / "batch-01.jsonl"
    for line in (
        "not json",
        json.dumps({"id": "GC-001"}),
        json.dumps({**one_case(), "id": "case one"}),
    ):
        drafts.write_text(line + "\n", encoding="utf-8")
        with pytest.raises(GoldError):
            write_sheet(drafts, tmp_path / "out.csv")


@pytest.fixture
def full(tmp_path):
    """Five batches drafted, sheeted and accepted, with the one change that completes GS-1."""
    drafts = spread()
    for b in range(5):
        path = tmp_path / "drafts" / f"batch-{b + 1:02d}.jsonl"
        path.parent.mkdir(exist_ok=True)
        path.write_text(
            "".join(json.dumps(d) + "\n" for d in drafts[b * 20 : (b + 1) * 20]),
            encoding="utf-8",
        )
        write_sheet(path, tmp_path / "review" / path.with_suffix(".csv").name)
    to_id = next(d["id"] for d in drafts if d["draft"]["tier"] == "transparency-only")
    batch_of = (int(to_id[3:]) - 1) // 20 + 1
    for sheet in sorted((tmp_path / "review").glob("*.csv")):
        owner_fills(
            sheet,
            {to_id: TO_HIGH_RISK} if sheet.stem == f"batch-{batch_of:02d}" else None,
        )
    return tmp_path


def test_second_build_with_no_change_writes_nothing(full):
    path, _meta, written = build(
        full / "review", full / "drafts", full / "gold", GUIDELINE
    )
    assert written and path.name == "gold-v1.jsonl"
    again, _, written_again = build(
        full / "review", full / "drafts", full / "gold", GUIDELINE
    )
    assert again == path and not written_again
    assert sorted(p.name for p in (full / "gold").iterdir()) == [
        "gold-v1.jsonl",
        "gold-v1.meta.json",
    ]


def test_quota_shortfalls_are_all_named(full):
    sheet = full / "review" / "batch-01.csv"
    owner_fills(
        sheet, decision="accept"
    )  # undo nothing; now drop one prohibited case by changing it
    rows = read_sheet(sheet)
    first = rows[0]["id"]
    owner_fills(
        sheet,
        {
            first: {
                **dict.fromkeys([c for c in COLUMNS if c.startswith("final_")], ""),
                "final_tier": "minimal",
                "final_art50": "false",
                "final_articles": "Art. 95(1)",
                "final_reason": "It is a minimal system.",
            }
        },
    )
    with pytest.raises(GoldError) as err:
        assemble(full / "review", full / "drafts", GUIDELINE)
    assert "GS-1: prohibited has 9 cases" in str(err.value)
    assert "GS-1: minimal has 21 cases" in str(err.value)


def test_a_case_in_two_sheets_is_refused(full):
    first = (
        (full / "drafts" / "batch-01.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    (full / "drafts" / "batch-06.jsonl").write_text(first + "\n", encoding="utf-8")
    write_sheet(full / "drafts" / "batch-06.jsonl", full / "review" / "batch-06.csv")
    owner_fills(full / "review" / "batch-06.csv")
    with pytest.raises(GoldError, match="more than one sheet"):
        assemble(full / "review", full / "drafts", GUIDELINE)


def test_i1_final_columns_filled_under_accept_are_reported(batch):
    drafts, sheet = batch(one_case())
    edit_rows(sheet, decision="accept", final_tier="minimal")
    assert any(
        "final columns are filled but the decision is accept" in p
        for p in problems(drafts, sheet)
    )


def test_a_change_identical_to_the_draft_is_reported(batch):
    case = one_case()
    drafts, sheet = batch(case)
    from lab.gold import record_to_cells

    finals = {f"final_{k}": v for k, v in record_to_cells(case["draft"]).items()}
    edit_rows(sheet, decision="change", **finals)
    assert any("write accept instead" in p for p in problems(drafts, sheet))


@pytest.mark.parametrize(
    "area, ok", [("4", True), ("4.0", True), ("²", False), ("four", False)]
)
def test_i2_area_cells_as_spreadsheets_export_them(batch, area, ok):
    drafts, sheet = batch(one_case())
    edit_rows(sheet, decision="change", **{**TO_HIGH_RISK, "final_area": area})
    found = problems(drafts, sheet)
    assert (found == []) is ok, found


def test_i3_a_guideline_without_a_version_is_a_clear_refusal(batch, tmp_path, capsys):
    from lab.gold import main

    drafts, sheet = batch(one_case())
    bad = tmp_path / "g.md"
    bad.write_text("# no version line\n", encoding="utf-8")
    assert (
        main(["check", str(sheet), "--drafts", str(drafts), "--guideline", str(bad)])
        == 1
    )
    assert "Version" in capsys.readouterr().err


@pytest.mark.parametrize(
    "draft_change",
    [
        {"draft": {**spread()[0]["draft"], "art50_flag": 1}},
        {"draft": {**spread()[0]["draft"], "articles": ["Art. 147"]}},
        {"tags": ["shiny"]},
        {"tags": "boundary"},
        {"draft": {**spread()[0]["draft"], "articles": ["Art. 5(1)(c); Art. 6"]}},
    ],
)
def test_i4_bad_drafts_are_refused_before_the_owner_sees_them(batch, draft_change):
    with pytest.raises(GoldError):
        batch(one_case(**draft_change))


@pytest.mark.parametrize(
    "transform",
    [
        lambda d: d + "\n",
        lambda d: "  " + d.replace(". ", ".  ", 1),
        lambda d: d.replace(" ", "\r\n", 1),
    ],
)
def test_i5_harmless_spacing_changes_are_not_differences(batch, transform):
    case = one_case()
    drafts, sheet = batch(case)
    edit_rows(sheet, decision="accept", description=transform(case["description"]))
    assert problems(drafts, sheet) == []


def test_capitalised_choices_are_accepted(batch):
    drafts, sheet = batch(one_case())
    edit_rows(
        sheet,
        decision="Change",
        **{**TO_HIGH_RISK, "final_tier": "High-Risk", "final_route": "Annex-III"},
    )
    assert problems(drafts, sheet) == []


def test_blank_rows_and_empty_right_hand_columns_are_ignored(batch):
    drafts, sheet = batch(one_case())
    edit_rows(sheet, decision="accept")
    lines = sheet.read_text(encoding="utf-8").splitlines()
    padded = (
        [lines[0] + ",,"]
        + [line + ",," for line in lines[1:]]
        + ["," * (len(COLUMNS) + 1)] * 2
    )
    sheet.write_text("\n".join(padded) + "\n", encoding="utf-8")
    assert problems(drafts, sheet) == []


def test_wrong_columns_are_named(tmp_path):
    sheet = tmp_path / "batch-01.csv"
    sheet.write_text(
        ",".join(c for c in COLUMNS if c != "decision") + ",verdict\n", encoding="utf-8"
    )
    with pytest.raises(
        GoldError, match="missing \\['decision'\\].*unexpected \\['verdict'\\]"
    ):
        read_sheet(sheet)


def test_a_sheet_without_a_matching_draft_file_says_how_to_name_it(tmp_path):
    from lab.gold import read_drafts

    with pytest.raises(GoldError, match="batch-NN.csv"):
        read_drafts(tmp_path / "batch-01 2.jsonl")


def test_non_utf8_sheet_says_how_to_export(tmp_path):
    sheet = tmp_path / "batch-01.csv"
    sheet.write_bytes(",".join(COLUMNS).encode() + b"\nGC-001,caf\xe9\n")
    with pytest.raises(GoldError, match="CSV UTF-8"):
        read_sheet(sheet)


def test_an_apostrophe_formula_cell_round_trips(batch):
    case = one_case()
    case["draft"] = {**case["draft"], "reason": "'=Scoring residents is banned."}
    drafts, sheet = batch(case)
    edit_rows(sheet, decision="accept")
    assert read_sheet(sheet)[0]["proposed_reason"] == "'=Scoring residents is banned."
    assert problems(drafts, sheet) == []


def test_a_gold_file_without_its_metadata_is_rewritten(full):
    _path, _, _ = build(full / "review", full / "drafts", full / "gold", GUIDELINE)
    (full / "gold" / "gold-v1.meta.json").unlink()
    again, meta, written = build(
        full / "review", full / "drafts", full / "gold", GUIDELINE
    )
    assert written and (full / "gold" / f"{again.stem}.meta.json").is_file()
    assert meta["sha256"]


@pytest.mark.parametrize(
    "draft_change",
    [
        {"reason": "It is a chatbot. "},
        {"reason": " It is a chatbot."},
        {"articles": [" Art. 5(1)(c)"]},
        {"reason": "''=It is banned."},
    ],
)
def test_drafts_that_would_not_read_back_are_refused(batch, draft_change):
    case = one_case()
    with pytest.raises(GoldError, match="read back|round trip"):
        batch({**case, "draft": {**case["draft"], **draft_change}})


def test_an_absurdly_long_area_is_refused_cleanly(batch):
    drafts, sheet = batch(one_case())
    edit_rows(sheet, decision="change", **{**TO_HIGH_RISK, "final_area": "9" * 400})
    assert any("whole number" in p for p in problems(drafts, sheet))


def test_a_draft_id_with_a_trailing_newline_is_refused(batch):
    with pytest.raises(GoldError, match="bad or repeated id"):
        batch(one_case(id="GC-001\n"))


def test_a_row_missing_its_trailing_cells_is_padded(batch):
    _drafts, sheet = batch(one_case())
    lines = sheet.read_text(encoding="utf-8").splitlines()
    lines[1] = lines[1].rsplit(",", 2)[
        0
    ]  # drop the owner_note and guideline_version cells
    sheet.write_text("\n".join(lines) + "\n", encoding="utf-8")
    row = read_sheet(sheet)[0]
    assert row["owner_note"] == "" and row["guideline_version"] == ""


def test_an_oversized_cell_is_a_clear_refusal(tmp_path):
    sheet = tmp_path / "batch-01.csv"
    sheet.write_text(
        ",".join(COLUMNS) + '\nGC-001,"' + "x" * 200_000 + '"\n', encoding="utf-8"
    )
    with pytest.raises(GoldError):
        read_sheet(sheet)


def test_a_draft_batch_without_a_sheet_is_named(full):
    (full / "drafts" / "batch-06.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(GoldError, match="batch-06.jsonl has no review sheet"):
        assemble(full / "review", full / "drafts", GUIDELINE)


def test_a_hand_edited_guideline_version_is_caught(batch):
    case = one_case(guideline_version="v0")
    drafts, sheet = batch(case)
    edit_rows(
        sheet,
        decision="accept",
        guideline_version=guideline_version(GUIDELINE.read_text(encoding="utf-8")),
    )
    assert any("differs from the draft's" in p for p in problems(drafts, sheet))


def test_non_list_articles_in_a_draft_are_refused_cleanly(batch):
    case = one_case()
    with pytest.raises(GoldError):
        batch({**case, "draft": {**case["draft"], "articles": 5}})


def test_a_unicode_line_separator_inside_a_draft_is_text(batch):
    case = one_case()
    case["description"] = case["description"].replace(
        " fictional", "\u2028fictional", 1
    )
    drafts, _sheet = batch(case)
    raw = drafts.read_text(encoding="utf-8")
    drafts.write_text(raw.replace("\\u2028", "\u2028"), encoding="utf-8")
    assert "\u2028" in drafts.read_text(encoding="utf-8")
    from lab.gold import read_drafts

    assert read_drafts(drafts)["GC-001"]["description"] == case["description"]


def test_claude_may_accept_only_clear_cases(batch):
    from lab.gold import CLAUDE_NOTE

    clear = one_case(tags=[])
    drafts, sheet = batch(clear)
    edit_rows(sheet, decision="accept", owner_note=f"{CLAUDE_NOTE} (clear-cut).")
    assert problems(drafts, sheet) == []
    edit_rows(sheet, decision="doubt", owner_note=CLAUDE_NOTE)
    assert any("only accept" in p for p in problems(drafts, sheet))
    hard = one_case(tags=["boundary"])
    drafts, sheet = batch(hard)
    edit_rows(sheet, decision="accept", owner_note=CLAUDE_NOTE)
    assert any("must be decided by the owner" in p for p in problems(drafts, sheet))


def test_the_gold_file_records_who_decided(full):
    from lab.gold import CLAUDE_NOTE

    for sheet in sorted((full / "review").glob("*.csv")):
        clear = [
            r["id"]
            for r in read_sheet(sheet)
            if not {"boundary", "art6-3"} & set(r["tags"].replace(" ", "").split(";"))
            and r["proposed_tier"] != "needs-human-review"
        ]
        if clear:
            break
    clear_id = clear[0]
    with sheet.open(encoding="utf-8", newline="") as f:
        raw = list(csv.DictReader(f))
    for r in raw:
        if r["id"] == clear_id:
            r["owner_note"] = CLAUDE_NOTE
    with sheet.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(raw)
    path, meta, _ = build(full / "review", full / "drafts", full / "gold", GUIDELINE)
    lines = path.read_text(encoding="utf-8").splitlines()
    cases = {json.loads(line)["id"]: json.loads(line) for line in lines}
    assert cases[clear_id]["decided_by"] == "claude"
    assert sum(c["decided_by"] == "claude" for c in cases.values()) == 1
    assert all(c["decided_by"] == "owner" for i, c in cases.items() if i != clear_id)
    assert meta["decided_by"] == {"owner": len(cases) - 1, "claude": 1}


@pytest.mark.parametrize(
    "case, decision",
    [
        (one_case(tags=["art6-3"]), "accept"),
        (one_case(draft={**spread()[0]["draft"]}, tags=[]), "change"),
    ],
)
def test_claude_cannot_decide_hard_cases_or_changes(batch, case, decision):
    from lab.gold import CLAUDE_NOTE

    drafts, sheet = batch(case)
    cells = {**TO_HIGH_RISK} if decision == "change" else {}
    edit_rows(sheet, decision=decision, owner_note=CLAUDE_NOTE, **cells)
    assert any("owner" in p for p in problems(drafts, sheet))


def test_claude_cannot_decide_a_review_case(batch):
    from lab.gold import CLAUDE_NOTE

    review = next(c for c in spread() if c["draft"]["tier"] == "needs-human-review")
    drafts, sheet = batch(review)
    edit_rows(sheet, decision="accept", owner_note=CLAUDE_NOTE)
    assert any("must be decided by the owner" in p for p in problems(drafts, sheet))


@pytest.mark.parametrize(
    "note, who",
    [
        ("Decided by Claude: clear.", "claude"),
        ("decided by claude", "claude"),
        ("", "owner"),
        ("Reviewed in chat.", "owner"),
        ("Note: Decided by Claude", None),
        ("I changed Claude's draft", None),
    ],
)
def test_who_decided_is_never_guessed(note, who):
    from lab.gold import decided_by

    assert decided_by({"owner_note": note}) == who


def test_an_ambiguous_note_is_refused(batch):
    drafts, sheet = batch(one_case(tags=[]))
    edit_rows(sheet, decision="accept", owner_note="Note: decided by Claude")
    assert any("mentions Claude" in p for p in problems(drafts, sheet))
