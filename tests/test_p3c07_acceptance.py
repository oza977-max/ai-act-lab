"""P3-C07 acceptance: the blind re-label, from sample to settled disagreements."""

import csv
import json
import subprocess
import sys

from conftest import ROOT

GOLD = ROOT / "data" / "gold" / "gold-v1.jsonl"
META = ROOT / "data" / "gold" / "gold-v1.meta.json"


def relabel(*args):
    return subprocess.run(
        [sys.executable, "-m", "lab.relabel", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def fill(sheet, labels):
    with sheet.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        row["relabel_tier"] = labels[row["id"]]
    with sheet.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def gold_tiers():
    return {
        c["id"]: c["gold"]["tier"]
        for c in map(json.loads, GOLD.read_text(encoding="utf-8").splitlines())
    }


def test_tc_gs_7_01_blind_sample_and_kappa(tmp_path):
    out = tmp_path / "relabel"
    too_soon = relabel(
        "sample",
        "--gold",
        str(GOLD),
        "--meta",
        str(META),
        "--out",
        str(out),
        "--today",
        "2026-12-24",
    )
    assert too_soon.returncode == 1 and "2 days" in too_soon.stderr
    assert not out.exists()

    result = relabel(
        "sample",
        "--gold",
        str(GOLD),
        "--meta",
        str(META),
        "--out",
        str(out),
        "--today",
        "2026-12-26",
    )
    assert result.returncode == 0, result.stderr
    record = json.loads((out / "record.json").read_text(encoding="utf-8"))
    aliases = record["aliases"]
    assert (
        len(aliases) == 20
        and record["gap_days"] == 3
        and record["gold_version"] == "v1"
    )
    sheet = (out / "sheet.csv").read_text(encoding="utf-8")
    assert sheet.splitlines()[0] == "id,description,relabel_tier,note"
    tiers = gold_tiers()
    # Blind: no gold id, no tier, and not in id order (ids would hint at the answers).
    assert "GC-" not in sheet and "GC-" not in "".join(aliases)
    with (out / "sheet.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert all(r["relabel_tier"] == "" and r["note"] == "" for r in rows)
    cases = {
        c["id"]: c
        for c in map(json.loads, GOLD.read_text(encoding="utf-8").splitlines())
    }
    assert all(r["description"] == cases[aliases[r["id"]]]["description"] for r in rows)
    assert list(aliases.values()) != sorted(aliases.values())
    assert "tier" not in (out / "record.json").read_text(encoding="utf-8").replace(
        "relabel_tier", ""
    )

    labels = {a: tiers[g] for a, g in aliases.items()}
    flipped = list(aliases)[:2]
    for a in flipped:
        labels[a] = "minimal" if labels[a] != "minimal" else "high-risk"
    fill(out / "sheet.csv", labels)
    scored = relabel("score", "--gold", str(GOLD), "--out", str(out))
    assert scored.returncode == 0, scored.stderr
    score = json.loads((out / "score.json").read_text(encoding="utf-8"))
    assert score["n"] == 20 and score["agreed"] == 18
    assert (
        score["kappa"] is not None and score["low"] <= score["kappa"] <= score["high"]
    )
    assert "Cohen's kappa" in scored.stdout and "95%" in scored.stdout

    # TC-GS-8-01: each disagreement is listed for the owner to resolve.
    with (out / "resolutions.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert sorted(r["id"] for r in rows) == sorted(aliases[a] for a in flipped)
    assert all(
        r["first_label"] == tiers[r["id"]] and r["resolution"] == "" for r in rows
    )
    open_ = relabel("settled", "--out", str(out))
    assert open_.returncode == 1 and "unresolved" in open_.stderr
    for r in rows:
        r["resolution"] = "first label stands: the owner misread the case"
    with (out / "resolutions.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    assert relabel("settled", "--out", str(out)).returncode == 0


def test_tc_gs_7_02_target_compared_after_rounding_to_two_decimals():
    from lab.relabel import meets_target

    assert meets_target(0.80) and meets_target(0.795)
    assert not meets_target(0.79) and not meets_target(0.7949)
    assert not meets_target(None)
