"""The bake-off comparison (P4-C04; BO-1, BO-3, BO-5, BO-7, BO-8).

Fixtures use five real gold cases. Candidate "aa" answers: GC-001 and GC-002 correct,
GC-003 with a valid but wrong record, GC-004 unreadable, GC-018 sent to human review.
So tier 3 of 5 (the review answer is right: gold says review), valid records 4 of 5,
share answered 3 of 5, answered-case 2 of 3:
four different numbers, so a column that reads the wrong count is caught.
"""

import hashlib
import json
import os
import textwrap

import pytest
from conftest import ROOT

from lab.bakeoff import BAKEOFF_PROMPT_SHA256
from lab.compare import CompareError, build_table, load_licence_verdicts, main
from lab.evaluate import evaluate, load_gold, load_outputs, metrics_json

REV_A = "a" * 40
REV_B = "b" * 40
CASES = ("GC-001", "GC-002", "GC-003", "GC-004", "GC-018")


def registry_entry(slug, revision, developer):
    return textwrap.dedent(
        f"""
        [models."{slug}"]
        repo = "org/{slug}-4bit"
        revision = "{revision}"
        original_model = "org/{slug}"
        card_url = "https://example.org"
        licence = "Apache-2.0"
        parameters = "1B"
        quantisation = "4-bit"
        developer = "{developer}"
        jurisdiction = "Nowhere"
        training_data_disclosure = "Web text, 1T tokens"
        converted_with = "n/a"
        checked_on = "2026-12-26"
        [models."{slug}".template]
        enable_thinking = false
        [models."{slug}".weights]
        "model.safetensors" = "{"c" * 64}"
        """
    )


def licence_text(rows):
    lines = [
        "<!-- licence-verdicts:start -->",
        "| slug | licence | country | L1 | L2 | L3 | L4 | L5 | L6 | L7 | verdict |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
        *rows,
        "<!-- licence-verdicts:end -->",
    ]
    return "intro\n\n" + "\n".join(lines) + "\n"


ROW_AA = "| aa | Apache-2.0 | Nowhere | pass | pass | pass | pass | pass | pass | pass | acceptable |"
ROW_BB = "| bb | Custom | Elsewhere | pass | conditional | pass | fail | pass | fail | fail | acceptable with conditions |"


@pytest.fixture
def setup(tmp_path):
    rows = {}
    for line in (ROOT / "data" / "gold" / "gold-v2.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["id"] in CASES:
            rows[row["id"]] = row
    gold_path = tmp_path / "gold.jsonl"
    gold_path.write_text("".join(json.dumps(rows[c]) + "\n" for c in CASES))
    registry = tmp_path / "models.toml"
    registry.write_text(
        registry_entry("aa", REV_A, "Org A") + registry_entry("bb", REV_B, "Org B")
    )
    licence = tmp_path / "licence-criteria.md"
    licence.write_text(licence_text([ROW_AA, ROW_BB]))
    results = tmp_path / "results" / "bakeoff"
    s = {"registry": registry, "licence": licence, "results": results, "gold": gold_path,
         "gold_rows": rows}  # fmt: skip
    record = {c: json.dumps(rows[c]["gold"]) for c in CASES}
    s["answers_aa"] = {
        "GC-001": record["GC-001"],
        "GC-002": record["GC-002"],
        "GC-003": record["GC-001"],  # valid record, wrong tier
        "GC-004": "not a record",
        "GC-018": record["GC-018"],  # sent to human review
    }
    write_run(s, results / "aa", "aa", REV_A, s["answers_aa"], seconds=6.5, peak=1.4)
    write_run(
        s,
        results / "bb",
        "bb",
        REV_B,
        dict.fromkeys(CASES, "x"),
        seconds=13.8,
        peak=2.08,
    )
    return s


def write_run(s, folder, slug, revision, answers, seconds=6.5, peak=1.4, **changes):
    folder.mkdir(parents=True, exist_ok=True)
    run = {"model": slug, "build_revision": revision, "prompt_version": "v3",
           "prompt_sha256": BAKEOFF_PROMPT_SHA256, "gold_version": "v2",
           "gold_sha256": hashlib.sha256(s["gold"].read_bytes()).hexdigest(),
           "settings": {"temperature": 0.0, "max_tokens": 400}, "status": "complete",
           "cases_planned": len(answers), "mean_seconds_per_case": seconds,
           "peak_memory_gb": peak, "run_date": "2026-12-27", **changes}  # fmt: skip
    (folder / "run.json").write_text(json.dumps(run))
    (folder / "outputs.jsonl").write_text(
        "".join(json.dumps({"id": i, "raw": raw}) + "\n" for i, raw in answers.items())
    )
    write_metrics(s, folder, run)


def write_metrics(s, folder, run):
    m = evaluate(load_gold(s["gold"]), load_outputs(folder / "outputs.jsonl"))
    (folder / "metrics.json").write_text(json.dumps(metrics_json(m, run)))


def table(s):
    return build_table(s["results"], s["registry"], s["licence"], s["gold"])


def row_of(text, slug):
    return next(line for line in text.splitlines() if line.startswith(f"| {slug} |"))


def edit_run(s, slug, **changes):
    path = s["results"] / slug / "run.json"
    run = {**json.loads(path.read_text()), **changes}
    path.write_text(json.dumps(run))


def test_tc_bo_3_01_every_row_has_all_five_measures(setup):
    text = table(setup)
    assert row_of(text, "aa") == (
        "| aa | 3 of 5 (60%; 23% to 88%) | 4 of 5 | 3 of 5 | 2 of 3 (67%; 21% to 94%) "
        "| 6.5 | 1.4 GB | acceptable |"
    )
    assert row_of(text, "bb") == (
        "| bb | 0 of 5 (0%; 0% to 43%) | 0 of 5 | 0 of 5 | not defined (0 cases) "
        "| 13.8 | 2.08 GB | acceptable with conditions |"
    )
    provenance = [
        line for line in text.splitlines() if line.startswith("| bb | Custom")
    ]
    assert provenance == [
        (
            "| bb | Custom | L2 fine-tuning and sharing: conditional; L4 stable terms: fail; "
            "L6 open, standard licence: fail; L7 legal exposure: fail | Org B | Elsewhere "
            "| Web text, 1T tokens |"
        )
    ]


def test_missing_answers_are_not_counted_as_valid_records(setup):
    folder = setup["results"] / "aa"
    lines = (folder / "outputs.jsonl").read_text().splitlines()
    (folder / "outputs.jsonl").write_text("\n".join(lines[:4]) + "\n")  # GC-018 missing
    write_metrics(setup, folder, json.loads((folder / "run.json").read_text()))
    assert "| aa | 2 of 5 (40%; 12% to 77%) | 3 of 5 | 3 of 5 |" in table(setup)


def test_tc_bo_1_01_an_excluded_candidate_is_shown_with_its_reason(setup):
    folder = setup["results"] / "bb"
    (folder / "metrics.json").unlink()
    (folder / "run.json").write_text(json.dumps({"model": "bb", "status": "excluded"}))
    (folder / "excluded.md").write_text(
        "# bb: excluded\n\n- Reason: peak memory 7.1 GB | above the 6.5 GB limit\n"
    )
    assert row_of(table(setup), "bb") == (
        "| bb | excluded: peak memory 7.1 GB / above the 6.5 GB limit | | | | | "
        "| acceptable with conditions |"
    )


def test_a_leftover_exclusion_beside_a_complete_run_is_refused(setup):
    (setup["results"] / "aa" / "excluded.md").write_text("- Reason: old\n")
    with pytest.raises(CompareError, match="aa.*disagree"):
        table(setup)


def test_a_silently_missing_candidate_is_refused(setup):
    (setup["results"] / "bb" / "run.json").unlink()
    with pytest.raises(CompareError, match="bb"):
        table(setup)


def test_an_unfinished_run_is_refused(setup):
    edit_run(setup, "bb", status="partial")
    with pytest.raises(CompareError, match="bb.*partial"):
        table(setup)


def test_a_run_naming_another_model_is_refused(setup):
    edit_run(setup, "bb", model="zzz")
    with pytest.raises(CompareError, match="bb.*zzz"):
        table(setup)


def test_a_run_of_a_build_the_registry_no_longer_pins_is_refused(setup):
    edit_run(setup, "bb", build_revision="d" * 40)
    with pytest.raises(CompareError, match="bb.*registry"):
        table(setup)


@pytest.mark.parametrize(
    "change",
    [{"prompt_sha256": "e" * 64}, {"gold_sha256": "e" * 64},
     {"settings": {"temperature": 0.7, "max_tokens": 400}},
     {"settings": {"temperature": 0.0, "max_tokens": 800}}],
)  # fmt: skip
def test_runs_not_on_the_pinned_exam_are_refused(setup, change):
    edit_run(setup, "bb", **change)
    with pytest.raises(CompareError, match="bb.*pinned exam"):
        table(setup)


def test_stale_metrics_are_refused(setup):
    path = setup["results"] / "aa" / "metrics.json"
    metrics = json.loads(path.read_text())
    metrics["measures"]["tier_accuracy"]["k"] = 4
    path.write_text(json.dumps(metrics))
    with pytest.raises(CompareError, match="aa.*metrics.json"):
        table(setup)


def test_metrics_scored_on_other_answers_are_refused(setup):
    folder = setup["results"] / "aa"
    (folder / "outputs.jsonl").write_text(
        "".join(json.dumps({"id": c, "raw": "x"}) + "\n" for c in CASES)
    )
    with pytest.raises(CompareError, match="aa.*metrics.json"):
        table(setup)


@pytest.mark.parametrize("key", ["mean_seconds_per_case", "peak_memory_gb"])
@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), -1.0, 0])
def test_a_run_without_usable_cost_figures_is_refused(setup, key, value):
    edit_run(setup, "bb", **{key: value})
    with pytest.raises(CompareError, match=f"bb.*{key}"):
        table(setup)


def test_licence_table_must_cover_every_candidate(setup):
    setup["licence"].write_text(licence_text([ROW_AA]))
    with pytest.raises(CompareError, match="bb"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


def test_licence_table_may_not_name_an_unknown_candidate(setup):
    setup["licence"].write_text(
        licence_text([ROW_AA, ROW_BB, ROW_AA.replace("| aa |", "| zz |")])
    )
    with pytest.raises(CompareError, match="zz"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


def test_licence_table_may_not_list_a_candidate_twice(setup):
    setup["licence"].write_text(licence_text([ROW_AA, ROW_BB, ROW_AA]))
    with pytest.raises(CompareError, match="aa has two rows"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


def test_licence_row_with_the_wrong_number_of_cells_is_refused(setup):
    setup["licence"].write_text(
        licence_text([ROW_AA.replace("| Nowhere |", "| No | where |"), ROW_BB])
    )
    with pytest.raises(CompareError, match="12 cells"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


def test_licence_line_that_is_not_a_row_is_refused(setup):
    setup["licence"].write_text(licence_text([ROW_AA, ROW_BB.lstrip("| ")]))
    with pytest.raises(CompareError, match="not a table row"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


def test_licence_value_outside_the_allowed_set_is_refused(setup):
    setup["licence"].write_text(
        licence_text(
            [ROW_AA.replace("| pass | acceptable", "| ok | acceptable"), ROW_BB]
        )
    )
    with pytest.raises(CompareError, match="ok"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


@pytest.mark.parametrize(
    ("row", "expected"),
    [(ROW_AA.replace("| Nowhere | pass", "| Nowhere | fail"), "not acceptable"),
     (ROW_AA.replace("| pass | acceptable", "| fail | acceptable"), "acceptable with conditions"),
     (ROW_BB.replace("acceptable with conditions", "acceptable"), "acceptable with conditions"),
     (ROW_BB.replace("| conditional |", "| fail |"), "not acceptable"),
     (ROW_BB.replace("| Elsewhere | pass | conditional | pass", "| Elsewhere | pass | conditional | fail"), "not acceptable")],
)  # fmt: skip
def test_a_verdict_that_does_not_follow_from_the_criteria_is_refused(
    setup, row, expected
):
    slug_rows = [row, ROW_BB] if row.startswith("| aa") else [ROW_AA, row]
    setup["licence"].write_text(licence_text(slug_rows))
    with pytest.raises(CompareError, match=f"expected '{expected}'"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


def test_licence_markers_must_be_present(setup):
    setup["licence"].write_text("no table here\n")
    with pytest.raises(CompareError, match="markers"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


def test_tc_bo_8_01_declined_olmo_is_on_record(setup):
    assert "- OLMo 2 1B Instruct: declined 2026-12-26 (decision D-BO-3)" in table(setup)


def test_declined_line_is_dropped_if_olmo_is_registered(setup):
    setup["registry"].write_text(
        setup["registry"].read_text() + registry_entry("olmo-2-1b", "f" * 40, "Ai2")
    )
    row = "| olmo-2-1b | Apache-2.0 | Nowhere | pass | pass | pass | pass | pass | pass | pass | acceptable |"
    setup["licence"].write_text(licence_text([ROW_AA, ROW_BB, row]))
    write_run(
        setup,
        setup["results"] / "olmo-2-1b",
        "olmo-2-1b",
        "f" * 40,
        dict.fromkeys(CASES, "x"),
    )
    text = table(setup)
    assert "| olmo-2-1b |" in text and "declined" not in text


def test_repeat_run_is_reported_when_present(setup):
    repeat = setup["results"].parent / "bakeoff-repeat" / "aa"
    write_run(setup, repeat, "aa", REV_A, setup["answers_aa"])
    assert "- aa: 5 of 5 identical labels" in table(setup)
    assert "5 of 5 raw answers identical, word for word" in table(setup)


def test_repeat_with_different_raw_text_but_same_labels_is_reported(setup):
    repeat = setup["results"].parent / "bakeoff-repeat" / "aa"
    write_run(
        setup, repeat, "aa", REV_A, {**setup["answers_aa"], "GC-004": "still not one"}
    )
    text = table(setup)
    assert "5 of 5 identical labels" in text and "4 of 5 raw answers identical" in text


def run_main(s, out):
    return main(["--results", str(s["results"]), "--registry", str(s["registry"]),
                 "--licence", str(s["licence"]), "--gold", str(s["gold"]),
                 "--out", str(out)])  # fmt: skip


def test_write_never_touches_the_recommendation(setup):
    recommendation = setup["results"] / "recommendation.md"
    recommendation.write_text("Claude's recommendation")
    out = setup["results"] / "comparison.md"
    assert run_main(setup, out) == 0 and "| aa |" in out.read_text()
    assert recommendation.read_text() == "Claude's recommendation"


@pytest.mark.parametrize(
    "name", ["recommendation.md", "Recommendation.md", "RECOMMENDATION.MD"]
)
def test_out_may_not_be_the_recommendation_in_any_case(setup, name):
    recommendation = setup["results"] / "recommendation.md"
    recommendation.write_text("keep")
    assert run_main(setup, setup["results"] / name) == 1
    assert recommendation.read_text() == "keep"


def test_out_may_not_be_a_link_to_the_recommendation(setup):
    recommendation = setup["results"] / "recommendation.md"
    recommendation.write_text("keep")
    link = setup["results"] / "comparison.md"
    os.symlink(recommendation, link)
    assert run_main(setup, link) == 1
    assert recommendation.read_text() == "keep"


def test_a_malformed_registry_is_a_refusal_not_a_crash(setup, capsys):
    setup["registry"].write_text("[models.\n")
    assert run_main(setup, setup["results"] / "comparison.md") == 1
    assert "compare:" in capsys.readouterr().err


def test_a_run_that_planned_fewer_cases_is_refused(setup):
    edit_run(setup, "bb", cases_planned=3)
    with pytest.raises(CompareError, match="bb.*planned 3"):
        table(setup)


def test_licence_table_with_other_columns_is_refused(setup):
    setup["licence"].write_text(
        licence_text([ROW_AA, ROW_BB]).replace("| verdict |", "| result |")
    )
    with pytest.raises(CompareError, match="columns"):
        load_licence_verdicts(setup["licence"], {"aa", "bb"})


def test_repeat_of_an_unregistered_slug_is_named_not_compared(setup):
    write_run(
        setup,
        setup["results"].parent / "bakeoff-repeat" / "zz",
        "zz",
        REV_A,
        setup["answers_aa"],
    )
    assert "- zz: not a registered candidate; not compared" in table(setup)


def test_a_repeat_that_cannot_be_compared_is_reported(setup):
    repeat = setup["results"].parent / "bakeoff-repeat" / "aa"
    write_run(setup, repeat, "aa", REV_A, setup["answers_aa"], prompt_sha256="e" * 64)
    assert "- aa: not comparable (" in table(setup)


def test_out_may_not_be_a_hard_link_to_the_recommendation(setup):
    recommendation = setup["results"] / "recommendation.md"
    recommendation.write_text("keep")
    link = setup["results"] / "other.md"
    os.link(recommendation, link)
    assert run_main(setup, link) == 1
    assert recommendation.read_text() == "keep"
