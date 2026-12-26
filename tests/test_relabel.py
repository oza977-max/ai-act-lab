"""Unit tests for the blind re-label (GS-7, GS-8)."""

import csv
import datetime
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
    assert a["ids"] == b["ids"] and len(set(a["ids"])) == 20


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
    record = sample(GOLD, META, tmp_path, LATER)
    t = tiers()
    write(
        tmp_path / "sheet.csv",
        lambda rows: [{**r, "relabel_tier": t[r["id"]]} for r in rows],
    )
    write(tmp_path / "sheet.csv", edit)
    assert record
    with pytest.raises(RelabelError, match=message):
        score(GOLD, tmp_path)


def test_capitalised_labels_are_accepted_and_full_agreement_scores_one(tmp_path):
    sample(GOLD, META, tmp_path, LATER)
    t = tiers()
    write(
        tmp_path / "sheet.csv",
        lambda rows: [{**r, "relabel_tier": t[r["id"]].upper()} for r in rows],
    )
    result = score(GOLD, tmp_path)
    assert result["agreed"] == 20 and result["kappa"] == 1.0 and result["meets_target"]
    assert unresolved(tmp_path) == []


def test_kappa_not_defined_when_every_label_is_the_same(tmp_path):
    record = sample(GOLD, META, tmp_path, LATER)
    gold = tmp_path / "gold.jsonl"
    cases = [json.loads(line) for line in GOLD.read_text(encoding="utf-8").splitlines()]
    for c in cases:
        c["gold"]["tier"] = "minimal"
    gold.write_text("".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")
    write(
        tmp_path / "sheet.csv",
        lambda rows: [{**r, "relabel_tier": "minimal"} for r in rows],
    )
    result = score(gold, tmp_path)
    assert record and result["kappa"] is None and not result["meets_target"]


def test_score_refuses_to_overwrite_resolutions(tmp_path):
    sample(GOLD, META, tmp_path, LATER)
    t = tiers()
    write(
        tmp_path / "sheet.csv",
        lambda rows: [{**r, "relabel_tier": t[r["id"]]} for r in rows],
    )
    score(GOLD, tmp_path)
    with pytest.raises(RelabelError, match="already exists"):
        score(GOLD, tmp_path)
