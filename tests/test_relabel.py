"""Unit tests for the blind re-label (GS-7, GS-8)."""

import csv
import datetime
import hashlib
import json

import pytest
from conftest import ROOT

from lab.relabel import RelabelError, sample, score, unresolved

GOLD = ROOT / "data" / "gold" / "gold-v1.jsonl"
META = ROOT / "data" / "gold" / "gold-v1.meta.json"
LATER = datetime.date(2026, 12, 26)


def tiers():
    return {
        c["id"]: c["gold"]["tier"]
        for c in map(json.loads, GOLD.read_text(encoding="utf-8").splitlines())
    }


def write(sheet, edit):
    with sheet.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    rows = edit(rows)
    with sheet.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def test_the_same_seed_picks_the_same_twenty(tmp_path):
    a = sample(GOLD, META, tmp_path / "a", LATER)
    b = sample(GOLD, META, tmp_path / "b", LATER)
    assert a["aliases"] == b["aliases"] and len(set(a["aliases"].values())) == 20


def test_exactly_two_days_is_allowed(tmp_path):
    assert (
        sample(GOLD, META, tmp_path / "r", datetime.date(2026, 12, 25))["gap_days"] == 2
    )


def test_sample_refuses_to_overwrite_a_sheet(tmp_path):
    sample(GOLD, META, tmp_path, LATER)
    with pytest.raises(RelabelError, match="already exists"):
        sample(GOLD, META, tmp_path, LATER)


@pytest.mark.parametrize(
    "edit, message",
    [
        (lambda rows: [{**r, "relabel_tier": ""} for r in rows], "must be one of"),
        (
            lambda rows: [{**r, "relabel_tier": "limited-risk"} for r in rows],
            "must be one of",
        ),
        (lambda rows: rows[:-1], "differ from the sampled ids"),
    ],
)
def test_score_refuses_an_incomplete_or_altered_sheet(tmp_path, edit, message):
    al = sample(GOLD, META, tmp_path, LATER)["aliases"]
    t = tiers()
    write(
        tmp_path / "sheet.csv",
        lambda rows: [{**r, "relabel_tier": t[al[r["id"]]]} for r in rows],
    )
    write(tmp_path / "sheet.csv", edit)
    with pytest.raises(RelabelError, match=message):
        score(GOLD, tmp_path)


def test_capitalised_labels_are_accepted_and_full_agreement_scores_one(tmp_path):
    al = sample(GOLD, META, tmp_path, LATER)["aliases"]
    t = tiers()
    write(
        tmp_path / "sheet.csv",
        lambda rows: [{**r, "relabel_tier": t[al[r["id"]]].upper()} for r in rows],
    )
    result = score(GOLD, tmp_path)
    assert result["agreed"] == 20 and result["kappa"] == 1.0 and result["meets_target"]
    assert unresolved(tmp_path) == []


def fake_gold(tmp_path, tier="minimal"):
    """A copy of the gold set with every tier changed, and a meta file that matches it."""
    cases = [json.loads(line) for line in GOLD.read_text(encoding="utf-8").splitlines()]
    for c in cases:
        c["gold"]["tier"] = tier
    gold = tmp_path / "gold.jsonl"
    gold.write_text("".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")
    meta = json.loads(META.read_text(encoding="utf-8"))
    meta["sha256"] = hashlib.sha256(gold.read_bytes()).hexdigest()
    (tmp_path / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    return gold, tmp_path / "meta.json"


def test_kappa_not_defined_when_every_label_is_the_same(tmp_path):
    gold, meta = fake_gold(tmp_path)
    sample(gold, meta, tmp_path / "r", LATER)
    write(
        tmp_path / "r" / "sheet.csv",
        lambda rows: [{**r, "relabel_tier": "minimal"} for r in rows],
    )
    result = score(gold, tmp_path / "r")
    assert result["kappa"] is None and not result["meets_target"]


def labelled(tmp_path, flip=0):
    """Sample and fill the sheet with the gold tiers, flipping the first `flip` rows."""
    al = sample(GOLD, META, tmp_path, LATER)["aliases"]
    t = tiers()

    def fill(rows):
        out = []
        for n, r in enumerate(rows):
            tier = t[al[r["id"]]]
            if n < flip:
                tier = "minimal" if tier != "minimal" else "high-risk"
            out.append({**r, "relabel_tier": tier})
        return out

    write(tmp_path / "sheet.csv", fill)
    return al


def test_score_refuses_to_run_twice(tmp_path):
    labelled(tmp_path)
    score(GOLD, tmp_path)
    with pytest.raises(RelabelError, match="cannot be re-scored"):
        score(GOLD, tmp_path)


def test_a_duplicated_row_is_refused(tmp_path):
    labelled(tmp_path)
    write(
        tmp_path / "sheet.csv",
        lambda rows: [*rows, {**rows[0], "relabel_tier": "prohibited"}],
    )
    with pytest.raises(RelabelError, match="more than once"):
        score(GOLD, tmp_path)


def test_a_changed_gold_file_is_refused(tmp_path):
    labelled(tmp_path)
    (tmp_path / "g").mkdir()
    gold, _ = fake_gold(tmp_path / "g")
    with pytest.raises(RelabelError, match="fingerprint"):
        score(gold, tmp_path)


def test_sample_refuses_a_gold_file_that_does_not_match_its_meta(tmp_path):
    gold, _ = fake_gold(tmp_path)
    with pytest.raises(RelabelError, match="fingerprint"):
        sample(gold, META, tmp_path / "r", LATER)


@pytest.mark.parametrize(
    "edit, message",
    [
        (lambda rows: [], "missing"),
        (lambda rows: rows[:1], "missing"),
        (
            lambda rows: [{**r, "second_label": "prohibited"} for r in rows],
            "labels differ",
        ),
        (lambda rows: [*rows, {**rows[0], "id": "GC-999"}], "not a disagreement"),
        (lambda rows: [{**r, "resolution": ""} for r in rows], "unresolved"),
    ],
)
def test_settled_needs_every_recorded_disagreement_resolved(tmp_path, edit, message):
    labelled(tmp_path, flip=3)
    score(GOLD, tmp_path)
    write(
        tmp_path / "resolutions.csv",
        lambda rows: [{**r, "resolution": "settled"} for r in rows],
    )
    assert unresolved(tmp_path) == []
    write(tmp_path / "resolutions.csv", edit)
    assert any(message in p for p in unresolved(tmp_path))


def test_short_rows_are_read_as_empty_cells_not_a_crash(tmp_path):
    labelled(tmp_path)
    text = (tmp_path / "sheet.csv").read_text(encoding="utf-8").splitlines()
    text[1] = text[1].rsplit(",", 2)[0]  # drop the tier and note cells of the first row
    (tmp_path / "sheet.csv").write_text("\n".join(text) + "\n", encoding="utf-8")
    with pytest.raises(RelabelError, match="must be one of"):
        score(GOLD, tmp_path)


def test_a_resorted_sheet_is_refused(tmp_path):
    labelled(tmp_path)
    write(
        tmp_path / "sheet.csv",
        lambda rows: [
            {**r, "description": d}
            for r, d in zip(rows, [x["description"] for x in rows][::-1])
        ],
    )
    with pytest.raises(RelabelError, match="re-sorted"):
        score(GOLD, tmp_path)


def test_a_repeated_resolution_is_refused(tmp_path):
    labelled(tmp_path, flip=2)
    score(GOLD, tmp_path)
    write(
        tmp_path / "resolutions.csv",
        lambda rows: (
            [{**r, "resolution": "x"} for r in rows] + [{**rows[0], "resolution": ""}]
        ),
    )
    assert any("more than once" in p for p in unresolved(tmp_path))


def test_extra_cells_are_refused(tmp_path):
    labelled(tmp_path, flip=1)
    score(GOLD, tmp_path)
    text = (tmp_path / "resolutions.csv").read_text(encoding="utf-8").splitlines()
    text[1] = text[1] + ",oops, a comma"
    (tmp_path / "resolutions.csv").write_text("\n".join(text) + "\n", encoding="utf-8")
    with pytest.raises(RelabelError, match="more cells"):
        unresolved(tmp_path)


def test_sample_refuses_when_any_earlier_output_remains(tmp_path):
    labelled(tmp_path)
    score(GOLD, tmp_path)
    (tmp_path / "sheet.csv").unlink()
    with pytest.raises(RelabelError, match="already exists"):
        sample(GOLD, META, tmp_path, LATER)


def test_blank_rows_added_by_a_spreadsheet_are_ignored(tmp_path):
    labelled(tmp_path)
    with (tmp_path / "sheet.csv").open("a", encoding="utf-8") as f:
        f.write(",,,\n,,,\n")
    assert score(GOLD, tmp_path)["n"] == 20
