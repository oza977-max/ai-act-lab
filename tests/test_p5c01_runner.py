"""P5-C01: scoring a saved copy with the slice 1 runner (ADR-020), trial mode, the seal stub.

TC-R2-TR-5-04 (copies are scored under the exam conditions), plus the runner's
--adapter and --gold options, adapter fingerprints in the repeat keys, trial runs
kept out of committed folders, `evaluate --trial`, and the minimal seal.
"""

import hashlib
import json

import pytest
from test_bakeoff_run import (
    StubGenerator,
    do_run,
    in_process_child,
    make_exam_files,
    read_run,
)

from lab import bakeoff, seal
from lab.bakeoff import BakeoffError, compare_runs, load_exam, run
from lab.evaluate import main as evaluate_main
from lab.train import adapter_sha256


@pytest.fixture
def exam_files(tmp_path):
    return make_exam_files(tmp_path)


@pytest.fixture
def adapter(tmp_path):
    folder = tmp_path / "adapters" / "step-0010"
    folder.mkdir(parents=True)
    (folder / "adapters.safetensors").write_bytes(b"weights")
    (folder / "adapter_config.json").write_text('{"fine_tune_type": "lora"}\n')
    return folder


def recording_child(files, seen):
    inner = in_process_child(files, StubGenerator())

    def child(command):
        seen.append(command)
        return inner(command)

    return child


def test_an_adapter_run_records_its_fingerprint_and_passes_the_copy_on(
    exam_files, adapter
):
    out = exam_files["root"] / "scored"
    seen = []
    code = run(
        "tiny",
        out=out,
        registry_path=exam_files["registry"],
        prompt_path=exam_files["prompt"],
        gold_path=exam_files["gold"],
        adapter=adapter,
        child=recording_child(exam_files, seen),
    )
    assert code == 0
    record = read_run(out)
    assert record["adapter_sha256"] == adapter_sha256(adapter)
    assert (
        record["adapter_sha256"]
        == hashlib.sha256(b"weights" + b'{"fine_tune_type": "lora"}\n').hexdigest()
    )
    command = seen[0]
    assert command[command.index("--adapter") + 1] == str(adapter.resolve())


def test_an_untrained_run_records_a_null_fingerprint(exam_files):
    out = exam_files["root"] / "results" / "tiny"
    assert do_run(exam_files) == 0
    assert read_run(out)["adapter_sha256"] is None


@pytest.mark.parametrize("missing", ["adapters.safetensors", "adapter_config.json"])
def test_an_incomplete_step_folder_is_refused(exam_files, adapter, missing):
    (adapter / missing).unlink()
    with pytest.raises(BakeoffError, match=missing):
        do_run(exam_files, adapter=adapter, out=exam_files["root"] / "scored")


def test_a_copy_changed_during_scoring_is_not_accepted(exam_files, adapter):
    inner = in_process_child(exam_files, StubGenerator())

    def child(command):
        (adapter / "adapters.safetensors").write_bytes(b"other weights")
        return inner(command)

    out = exam_files["root"] / "scored"
    code = run(
        "tiny",
        out=out,
        registry_path=exam_files["registry"],
        prompt_path=exam_files["prompt"],
        gold_path=exam_files["gold"],
        adapter=adapter,
        child=child,
    )
    assert code == 1
    assert read_run(out)["status"] == "excluded"
    assert "changed" in read_run(out)["reason"]


def test_an_adapter_run_is_never_a_repeat_of_an_untrained_one(exam_files, adapter):
    plain, tuned = exam_files["root"] / "plain", exam_files["root"] / "tuned"
    do_run(exam_files, out=plain)
    do_run(exam_files, out=tuned, adapter=adapter)
    with pytest.raises(BakeoffError, match="adapter_sha256"):
        compare_runs(plain, tuned)


def test_a_trial_inside_the_repository_goes_under_work(exam_files, monkeypatch):
    root = exam_files["root"]
    monkeypatch.setattr(bakeoff, "ROOT", root)
    monkeypatch.setattr(bakeoff, "WORK_DIR", root / "work")
    with pytest.raises(BakeoffError, match="under work/"):
        do_run(exam_files, limit=2, out=root / "docs" / "trial")
    assert do_run(exam_files, limit=2, out=root / "work" / "trial") == 0


def test_a_case_file_needs_its_gold_version(exam_files):
    meta_path = exam_files["gold"].with_name("gold-v2.meta.json")
    meta = json.loads(meta_path.read_text())
    del meta["gold_version"]
    meta_path.write_text(json.dumps(meta))
    with pytest.raises(BakeoffError, match="gold_version"):
        load_exam(exam_files["prompt"], exam_files["gold"])


# ---------- the seal (minimal until P8-C01) ----------


def test_a_case_file_holding_a_test_id_is_sealed(tmp_path):
    assert seal.is_sealed([("T-001", "A fictional case.")], tmp_path) is True
    assert seal.is_sealed([("GC-001", "A fictional case.")], tmp_path) is False


def test_a_renamed_test_case_is_still_sealed_by_its_description(tmp_path):
    (tmp_path / "data" / "test").mkdir(parents=True)
    fingerprint = seal.description_sha256("A  fictional\ncase. ")
    (tmp_path / "data" / "test" / "test-v1.hashes.txt").write_text(fingerprint + "\n")
    assert seal.is_sealed([("GC-900", "A fictional case.")], tmp_path) is True


def test_the_runner_refuses_a_sealed_case_file(exam_files, monkeypatch):
    lines = exam_files["gold"].read_text().splitlines()
    first = json.loads(lines[0])
    first["id"] = "T-001"
    lines[0] = json.dumps(first)
    exam_files["gold"].write_text("\n".join(lines) + "\n")
    meta_path = exam_files["gold"].with_name("gold-v2.meta.json")
    meta = json.loads(meta_path.read_text())
    meta["sha256"] = hashlib.sha256(exam_files["gold"].read_bytes()).hexdigest()
    meta_path.write_text(json.dumps(meta))
    with pytest.raises(BakeoffError, match="sealed"):
        load_exam(exam_files["prompt"], exam_files["gold"])


# ---------- evaluate --trial and the report header (TC-R2-TR-5-04) ----------


def trial(exam_files, adapter=None):
    out = exam_files["root"] / "work" / "trial"
    assert do_run(exam_files, limit=2, out=out, adapter=adapter) == 0
    return out


def test_a_trial_is_refused_without_the_trial_flag(exam_files, capsys):
    out = trial(exam_files)
    assert evaluate_main(["--gold", str(exam_files["gold"]), "--run", str(out)]) == 1
    assert "--trial" in capsys.readouterr().err


def test_evaluate_trial_scores_only_the_answered_cases_and_says_so(exam_files):
    out = trial(exam_files)
    assert (
        evaluate_main(["--gold", str(exam_files["gold"]), "--run", str(out), "--trial"])
        == 0
    )
    report = (out / "report.md").read_text()
    assert "TRIAL" in report and "not evidence" in report
    metrics = json.loads((out / "metrics.json").read_text())
    assert metrics["trial"] is True
    assert metrics["measures"]["tier_accuracy"]["n"] == 2


def test_evaluate_trial_refuses_a_complete_run(exam_files, capsys):
    out = exam_files["root"] / "full"
    do_run(exam_files, out=out)
    assert (
        evaluate_main(["--gold", str(exam_files["gold"]), "--run", str(out), "--trial"])
        == 1
    )
    assert "not a trial" in capsys.readouterr().err


def test_tc_r2_tr_5_04_a_scored_copy_shows_the_exam_conditions(exam_files, adapter):
    out = trial(exam_files, adapter)
    evaluate_main(["--gold", str(exam_files["gold"]), "--run", str(out), "--trial"])
    report = (out / "report.md").read_text()
    prompt_sha = hashlib.sha256(exam_files["prompt"].read_bytes()).hexdigest()
    conditions = next(
        l for l in report.splitlines() if l.startswith("Exam conditions:")
    )
    assert f"prompt zero-shot-v3 ({prompt_sha[:12]})" in conditions
    assert "gold v2" in conditions
    assert "temperature 0" in conditions
    assert "maximum 400 tokens" in conditions
    assert "thinking off" in conditions
    assert f"adapter {adapter_sha256(adapter)[:12]}" in report
    assert "temperature 0.7" not in report and "thinking on" not in report


def test_scoring_a_copy_never_defaults_to_the_bakeoff_folder(exam_files, adapter):
    with pytest.raises(BakeoffError, match="needs its own folder"):
        run(
            "tiny",
            registry_path=exam_files["registry"],
            prompt_path=exam_files["prompt"],
            gold_path=exam_files["gold"],
            adapter=adapter,
            child=in_process_child(exam_files, StubGenerator()),
        )


def test_a_copy_is_never_scored_into_the_bakeoff_evidence(
    exam_files, adapter, monkeypatch
):
    monkeypatch.setattr(bakeoff, "EVIDENCE_DIRS", (exam_files["root"] / "results",))
    with pytest.raises(BakeoffError, match="never scored into results/bakeoff"):
        run(
            "tiny",
            registry_path=exam_files["registry"],
            prompt_path=exam_files["prompt"],
            gold_path=exam_files["gold"],
            adapter=adapter,
            replace=True,
            out=exam_files["root"] / "results" / "tiny",
            child=in_process_child(exam_files, StubGenerator()),
        )


def test_a_copy_is_never_scored_into_the_repeat_run_evidence(
    exam_files, adapter, monkeypatch
):
    repeat = exam_files["root"] / "results" / "bakeoff-repeat"
    monkeypatch.setattr(
        bakeoff, "EVIDENCE_DIRS", (exam_files["root"] / "results" / "bakeoff", repeat)
    )
    with pytest.raises(BakeoffError, match="never scored into"):
        run(
            "tiny",
            registry_path=exam_files["registry"],
            prompt_path=exam_files["prompt"],
            gold_path=exam_files["gold"],
            adapter=adapter,
            replace=True,
            out=repeat / "tiny",
            child=in_process_child(exam_files, StubGenerator()),
        )
