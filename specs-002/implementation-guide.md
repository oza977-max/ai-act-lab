# AI Act Lab — Implementation Guide (Slice 2)

**Date:** 2026-12-27
**Status:** approved by the owner, 2026-12-27; revised after design review 002 (owner triage 2026-12-28)
**Inputs:** `specs-002/cross-cutting.md`, `specs-002/training-and-measurement.md`, `test-cases/test-cases-002.md`; slice 1's `specs/` for everything reused

*The build order for slice 2: four phases, P5 to P8, each chunk small enough to finish and test in one sitting. Phase numbering starts at P5 because slice 1 used P1 to P4.*

## Expert Panel

| Expert | Work | Role in This Document |
|---|---|---|
| Mike Cohn | *Agile Estimating and Planning*; *User Stories Applied* | Small, vertical, testable chunks; batches split by data |
| Andrew Hunt & David Thomas | *The Pragmatic Programmer* | A tracer bullet through the riskiest seam first: train, save, score |
| Kent Beck | *Test-Driven Development* | Tests inside every chunk |
| Michael Feathers | *Working Effectively with Legacy Code* | Every module demanded by a consumer (wiring matrix) |
| Martin Kleppmann | *Designing Data-Intensive Applications* | Share-nothing parallel work: test-set drafting beside training runs |

## Dependency Network

| Chunk | Depends on | Enables | Parallel with |
|---|---|---|---|
| P5-C01 Spike and tracer: our training step, memory guard, train, save, score | slice 1 | all | none |
| P5-C02 Reuse the frozen layers' work | P5-C01 | P6-C09, P7-C03 | none |
| P5-C03 Rented large-model baseline | slice 1 | P8-C09 | all of P6 and P7 |
| P6-C01 Example checks and near-copy filter | P5-C01 | P6-C02, P6-C03, P8-C01 | none |
| P6-C02 Spot-check flow | P6-C01 | P6-C04 | P6-C03 |
| P6-C03 Mix, sector and freeze tooling | P6-C01 | P6-C04 | P6-C02 |
| P6-C04 to P6-C08 Batches 1 to 5 (P6-C08 ends with the freeze) | P6-C02, P6-C03, then each previous batch | P6-C09, P8-C02 | P7-C01, P7-C02 |
| P6-C09 Memory test on the real lines (owner) | P6-C08, P7-C01 | P7-C03 | P8 drafting |
| P6-C10 Early look: train on 100 and on 200 (D-S2-28) | P5-C02, P6-C02, batches 1 and 2 accepted | none (a look, not a run) | P6-C03 |
| P7-C01 Run machinery | P5-C01 | P6-C09, P7-C03 | P6 batches |
| P7-C02 Selection rule | P5-C01 | P7-C03 (rule committed before any score), P7-C07, P8-C01, P8-C08 | P6 batches |
| P7-C03 to P7-C05 Runs 1 to 3 (owner) | P6-C09, P7-C01, P7-C02 | P7-C06 | P8-C02 to P8-C08 |
| P7-C06 Run 4 (owner, one change) | P7-C05 | P7-C07 | P8 drafting |
| P7-C07 Choose the adapter | P7-C06 | P8-C09 | P8 drafting |
| P8-C01 Test-set tooling and sealing | P6-C01, P7-C02 | P8-C02, P8-C08, P8-C09 | P6 batches, P7 |
| P8-C02 to P8-C06 Test batches 1 to 5 (owner judges) | P6-C08 (freeze), P8-C01 | P8-C07 | P7 runs |
| P8-C07 Build and seal the test set | P8-C06 | P8-C09 | P7 runs |
| P8-C08 Final-report tooling and dress rehearsal | P7-C02, P8-C01 | P8-C09 | P7 runs, P8 drafting |
| P8-C09 Owner runs the final test | P7-C07, P8-C07, P8-C08 | P8-C10 | none |
| P8-C10 End-to-end closure, slices 1 and 2 | P8-C09 | slice 3 | none |

```
Track A (tools):  P5-C01 ─> P6-C01 ─┬─> P6-C02 ─┐
                                     └─> P6-C03 ─┴─> P6-C04..C08 (5 batches, freeze) ─> P6-C09 (memory test) ─┐
                  P5-C01 ─> P7-C01, P7-C02 ────────────────────────────────────────────────────────────────────┴─> P7-C03..C06 (4 runs) ─> P7-C07 ─┐
Track B (test):   P6-C01, P7-C02 ─> P8-C01 ── after freeze ─> P8-C02..C06 (5 test batches) ─> P8-C07 ─────────────────────────────────────────────┤
                  P7-C02, P8-C01 ─> P8-C08 (report tooling, dress rehearsal) ─────────────────────────────────────────────────────────────────────┴─> P8-C09 ─> P8-C10
```

**Critical path:** P5-C01 → P6-C01 → P6-C02 → P6-C04 to P6-C08 → P6-C09 → P7-C03 to P7-C06 → P7-C07 → P8-C09 → P8-C10. The four training runs are the longest stretch. Their machine time is unknown until the P5-C01 spike measures seconds per step. The design aims for about 1 to 2 hours a run, with a 10-hour ceiling that triggers a decision (cross-cutting ADR-023). Scoring adds about 30 minutes a run. The test set is drafted and judged while the runs train.

## Wiring matrix

| Entry point | Consumed modules | Wiring chunk | Demanded by |
|---|---|---|---|
| `python -m lab.train memory-test` / `tracer` | `lab.examples.build_lines`, `lab.trainchild` (child process), `lab.prompt.render_chat`, run-record writer | P5-C01 | P5-C01 (TC-R2-TD-7-01, the spike's memory and token checks) |
| `lab.trainchild` | `lab.prompt.render_chat`, our own step loop, `FrozenLayers` (inside the module) | P5-C01, P5-C02 | P5-C01 (the spike) |
| `python -m lab.rented try` / `run` | `lab.bakeoff.load_exam`, `lab.evaluate` | P5-C03 | P5-C03 (TC-R2-ME-9-01) |
| `python -m lab.bakeoff run --adapter --out --gold`, `python -m lab.evaluate --trial` | `lab.prompt.render_chat`, existing generator with adapter path, `lab.seal.is_sealed` (stub until P8-C01) | P5-C01 | P5-C01 (TC-R2-TR-5-04) |
| `python -m lab.examples check` / `sample` / `spotcheck` / `sectors` / `freeze` | `lab.records`, `lab.similarity`, `lab.examples`, `lab.spotcheck` | P6-C01, P6-C02, P6-C03 | P6-C04 (the first batch must be checkable) |
| `python -m lab.train early-look` | `lab.examples.build_lines`, `lab.spotcheck.load_state`, `lab.trainchild`, run-record writer | P6-C10 | P6-C10 (the owner's two early-look predictions, D-S2-28) |
| `python -m lab.train run` / `score` | `lab.examples.build_lines`, `lab.trainchild`, `lab.bakeoff` | P7-C01 | P6-C09 (the memory test on real lines); P7-C03 (the owner's run 1) |
| `python -m lab.select` | `lab.select.choose` | P7-C02 | P7-C07 (TC-R2-TR-6-01) |
| `python -m lab.testset check` / `build` / `leakage` | `lab.gold` (parameterised), `lab.similarity`, `lab.seal` | P8-C01 | P8-C02 (the first test batch must be checkable) |
| `python -m lab.bakeoff run --final`, `python -m lab.evaluate --final` | `lab.seal`, `lab.select.choose` | P8-C01 | P8-C01 (TC-R2-TR-8-02); P8-C09 (the owner's final test) |
| `python -m lab.final` | `lab.final.verdict`, `lab.stats`, `lab.seal` | P8-C08 | P8-C08 (the dress rehearsal); P8-C09 (the final report) |
| `python -m lab.articles check` | `lab.articles.is_valid` | P8-C08 | P8-C08 (TC-R2-ME-6-01) |
| `python -m lab.closure` | every entry point above and slice 1's, in a fresh clone (training-and-measurement ADR-025) | P8-C10 | P8-C10 (TC-R2-LG-3-01) |
| `lab.similarity` | (internal leaf: used by `lab.examples`, `lab.testset`) | P6-C01 | P6-C01 (TC-R2-TD-8-01) |
| `lab.seal` | (internal leaf: used by the case loader in `lab.bakeoff` and `lab.evaluate`, and by `lab.testset`, `lab.final`) | P8-C01 | P8-C01 (the seal unit tests by id, hash, copy, rename and child-run) |

## Build Phases

The first user-facing chunk, P5-C01, is a thin end-to-end slice: build one training line, train a few steps with our training step, save a copy, and score it with the real runner. Before that, it proves the riskiest assumption in the slice.

Every chunk's done-criteria:
- tests green;
- a learning-log entry (lesson, recap, check questions);
- the README and stats refreshed at milestones;
- a commit through the guard.

### Phase 5 — Spike and tracer: train, save and score

**P5-C01 Spike and tracer (Claude about 5 hours; owner about 1 hour).**

**The spike comes first.** It is a time-boxed proof that our training step works (cross-cutting ADR-023):
- On one 5,000-token fixture line, run the exam instructions without gradients, carrying the cache, then the case and answer with gradients and answer-only output.
- Check: the token ids equal the runner's (ADR-024); the gradients of the two-part step equal those of a plain full pass on a short line (the gradient test, ADR-023); the loss falls over a few steps; peak memory (both the watchdog's figure and mlx's own) and seconds per step are recorded.
- **If the carried cache does not work in training mode, stop here.** Bring the owner options before any example is written.

Then, built test-first:
- Add `work/` to `.gitignore`, and add the guard rules for adapters and work files.
- Twelve fixture examples written for tests only (never training data), with descriptions near 200 words.
- `prompt.render_chat` moved out of the runner, so the runner and the child share one call.
- `lab.trainchild` with the per-step JSON callback.
- The memory guard and step folders (ADR-013).
- `train memory-test --lines fixture` and `train tracer`.
- `bakeoff run --adapter --out --gold`, and `evaluate --trial`.

The owner then:
1. writes a prediction in the memory-test notebook entry;
2. runs the fixture memory test;
3. runs the 20-step tracer.

Claude scores the tracer's copy on 5 gold cases in trial mode under `work/`.

The notebook entry records peak memory and seconds per step, which replace the time estimate. Learning entry: the guide to reading a run (R2-LG-4).

Tests: TC-R2-TD-7-01, TC-R2-TD-7-02, TC-R2-TR-5-04, TC-R2-LG-4-01, TC-R2-LG-4-02.

*If memory fails even at 1 layer, stop and bring the owner the shorter-prompt option (ADR-023).*

**P5-C02 Reuse the frozen layers' work (added 2026-12-28).** The frozen layers read the instructions once instead of at every step (cross-cutting ADR-026). Built test-first against the full-pass reference, then measured on the tracer. Tests: `tests/test_p5c02_reuse.py`.

**P5-C03 Rented large-model baseline (added 2026-12-28).** `python -m lab.rented try` and `run` (ADR-029): the exam sent case by case to a hosted model, each in a new conversation, resumable, scored by `lab.evaluate`, with a summary against the rule. No access key: the owner signs in once. Tests: TC-R2-ME-9-01 to TC-R2-ME-9-04.

### Phase 6 — Training examples

**P6-C01 Example checks and near-copy filter (about 3 hours).** Commit `data/train/near-copy.toml` (threshold 0.5) and `data/train/sectors.toml` first. Then build:
- `lab.similarity`;
- `examples check`, with the review-needs-an-article rule and the length ceiling, and the batch report;
- the gold finance share, printed by `examples sectors --gold`.

Tests: TC-R2-TD-1-01 to TC-R2-TD-1-04, TC-R2-TD-3-04, TC-R2-TD-4-01 to TC-R2-TD-4-03, TC-R2-TD-5-01 to TC-R2-TD-5-03, TC-R2-TD-6-02, TC-R2-TD-8-01 to TC-R2-TD-8-04, TC-R2-TD-9-01 to TC-R2-TD-9-03.

**P6-C02 Spot-check flow (about 1.5 hours).** `examples sample` and `spotcheck`: the stop rule, the cause column, and recorded corrections. Tests: TC-R2-TD-10-01 to TC-R2-TD-10-04.

**P6-C03 Mix, sector and freeze tooling (about 2 hours).** A running mix report after each batch; `examples freeze` per ADR-017, including the eight-sector condition, the never-train refusal and the lock. Tests: TC-R2-TD-2-01 to TC-R2-TD-2-04, TC-R2-TD-3-01 to TC-R2-TD-3-03, TC-R2-TD-6-01, TC-R2-TD-11-01 to TC-R2-TD-11-03, TC-R2-TD-12-01, TC-R2-TD-12-02, TC-R2-TS-4-02.

**P6-C04 to P6-C08 Batches 1 to 5 (Claude about 45 minutes each; owner about 10 minutes each).** Each batch:
- Claude writes 100 examples to the running mix, without reading gold or test text;
- `examples check`, then top-up until 100 are kept;
- the owner checks 10.

P6-C08 ends with `examples freeze` and the leakage and sector reports.

**P6-C09 Memory test on the real lines (owner about 20 minutes; machine about 15 minutes).** Once the set is frozen: the owner writes a prediction, then runs `train memory-test --lines frozen` on the 10 longest real lines, with one validation pass and one save. Its result gates run 1 (R2-TR-2). Tests: TC-R2-TR-2-01 to TC-R2-TR-2-03 (on the real record).

**P6-C10 Early look (about 1.5 hours, added 2026-12-29 for D-S2-28).** `train early-look --batches N` trains on batches 1 to N under the same memory guard as the tracer. It refuses without a notebook entry headed `early-look: NNN` (the number of examples) that carries the owner's prediction. It also refuses unless every batch is accepted by the spot-check with an unchanged file, and if that look already has a complete record (a stopped attempt is kept as `early-look-NNN-attempt-K` and may be run again). It runs two passes in shuffled order with one save at the end and no validation. It writes `results/training/early-look-NNN.json` and the loss log, appends the result to the notebook entry and prints the scoring commands. The lines and the copy stay in `work/`. Scoring uses the existing `bakeoff run --adapter` and `evaluate`.

### Phase 7 — Training runs

**P7-C01 Run machinery (about 4 hours).** `train run`, with:
- every ADR-021 refusal, derived counting and repeats;
- `--change`;
- the notebook-header check;
- line rebuilding with hashes, the base-model check, and `loss.csv`.

Also `train score` over each saved copy, with fingerprint checks, and `train queue` for runs 1 to 3 (ADR-027): it refuses unless all three predictions are committed, scores each run before the next, and stops at the first run that does not complete.

Tests: TC-R2-TR-1-01 to TC-R2-TR-1-03, TC-R2-TR-3-01 to TC-R2-TR-3-06, TC-R2-TR-4-01 to TC-R2-TR-4-03, TC-R2-TR-5-01 to TC-R2-TR-5-03, TC-R2-TR-7-01 to TC-R2-TR-7-03, TC-R2-LG-1-01, TC-R2-LG-1-02, TC-R2-LG-2-01.

**P7-C02 Selection rule (about 2 hours).** Commit `docs/training/selection-rule.md`, then build `lab.select` per ADR-019, with the stamp check and `selection.json`. This must be committed before P7-C03's first score. Tests: TC-R2-TR-6-01 to TC-R2-TR-6-06.

**P7-C03 to P7-C05 Runs 1 to 3 (owner; machine time measured in P5-C01).** Learning rates 5e-5, 1e-4, 2e-4. The owner may start them one by one, or all three with `train queue` after writing all three predictions (ADR-027). For each run:
1. the owner writes a prediction under the fixed notebook header;
2. the owner runs the given command and watches it;
3. Claude scores the three copies and writes the notebook entry.

**P7-C06 Run 4 (owner).** After runs 1 to 3, Claude brings the owner options for the one change, with a recommendation. The change may not touch the training data. The owner chooses and runs it.

**P7-C07 Choose the adapter (about 15 minutes).** Run `python -m lab.select`; the owner reads `selection.md`.

### Phase 8 — Test set and the final result

**P8-C01 Test-set tooling and sealing (about 4 hours).** Build:
- `lab.seal`, inside the shared case loader;
- the parameterised `gold` checks;
- `testset check` (near-copies refused per batch), `build` and `leakage`;
- `testset judge`, the one-case-at-a-time page (ADR-028);
- `--final` with the use record (`started`, `finished`, `failed`), the one-untrained-and-one-adapter rule, and the re-score path.

Tests: TC-R2-TR-8-01 to TC-R2-TR-8-04, TC-R2-TS-1-01 to TC-R2-TS-1-03, TC-R2-TS-2-01, TC-R2-TS-3-01, TC-R2-TS-3-02, TC-R2-TS-4-01, TC-R2-TS-4-03, TC-R2-TS-5-01 to TC-R2-TS-5-03, TC-R2-TS-6-02, plus the seal unit tests.

**P8-C02 to P8-C06 Test batches 1 to 5 (Claude about 40 minutes each in a separate session; owner 40 to 60 minutes each).** Only after the freeze (R2-TS-2). Claude drafts 20 cases to the gold spread; `testset check` refuses near-copies. The owner judges every hard case, as for gold. Tests: TC-R2-TS-2-02.

**P8-C07 Build and seal the test set (about 20 minutes).** `testset build`, which refuses without a passing leakage report against training and gold.

**P8-C08 Final-report tooling and dress rehearsal (about 4 hours).** Build `lab.final` per ADR-022 (with `paired.json` and the answer-level citation share) and `articles check`.

Then a dress rehearsal in rehearsal mode (ADR-018), on a copy of the gold set under `work/rehearsal/`, with its own use record:
- score the untrained model and a tracer copy with `--final`;
- run `lab.final`.

It is committed as rehearsal evidence, never as a result.

Tests: TC-R2-ME-1-01 to TC-R2-ME-8-02, TC-R2-TS-6-01.

**P8-C09 The final test (owner about 30 minutes; machine about 20 minutes).** The owner:
1. writes the final-test notebook entry, with a prediction;
2. scores the untrained model, then the chosen adapter, on the sealed test set with `--final`;
3. runs `python -m lab.final`.

The notebook entry records the command, what appeared on screen, the duration, and that the owner ran it. The result is published as measured.

**P8-C10 End-to-end closure, slices 1 and 2 (about 3 hours).** Extend `lab.closure` per ADR-025: the guide list, slice 2 steps, and the fixture mode for each wiring row. Then run slices 1 and 2 end to end from a fresh copy. Tests: TC-R2-LG-3-01, TC-R2-LG-3-02.

## Claude-specific chunking

- Each chunk loads this guide, both cross-cutting specs, and its section of `training-and-measurement.md`.
- Example batches and test batches are written in separate sessions (R2-TS-2). The test-drafting session never opens `data/train/`, and its handover carries no case text. This is a procedural control, and the final report says so.
- A chunk over about 4 hours is split by data, not by operation.

## Test co-location

Tests are written inside each chunk, first, and named by TC ID (for example `test_tc_r2_tr_6_01_most_accurate_eligible_copy`). No chunk ends red. Slice 1's 626 tests must still pass at every commit.

## Parallel work

- While the owner checks example batches, Claude builds P7-C01, P7-C02, P8-C01 and P8-C08. These are separate modules with no shared files.
- While runs train, the test set is drafted and judged (after the freeze).
- Only one writer touches any file at a time:
  - `bakeoff.py` and `evaluate.py` are changed in P5-C01 and P8-C01 only, never in parallel;
  - `gold.py` is changed in P8-C01 only.

## Integration closure

P8-C10 runs slices 1 and 2 end to end from a clean checkout and checks every wiring row in both guides. Nothing is left to be wired later.

## Next step

A focused re-check of these specs against design review 002's themes. Then `/gvm-build` starts at P5-C01, with the spike.

## Changelog

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-27 | First version. Starts at P5 to avoid collision with slice 1's build phases P1 to P4 | Slice 2 specs | owner/AI |
| 2026-12-28 | `lab.spotcheck` added to the wiring matrix | P6-C02 built | owner/AI |
| 2026-12-28 | P5-C03: Claude Sonnet 5.6 through the owner's sign-in, no access key | Owner decision D-S2-27 | owner/AI |
| 2026-12-28 | P5-C03 added (rented large-model baseline) | Owner decision D-S2-26 | owner/AI |
| 2026-12-28 | P5-C02 added (reuse of frozen work); `train queue` in P7-C01; `testset judge` in P8-C01 | Owner decisions D-S2-23 to D-S2-25: finish sooner with the same evidence | owner/AI |
| 2026-12-28 | Re-check fixes: gradient test and both memory figures in the spike (N1, N4); rehearsal mode (N2) | Design review 002 re-check | owner/AI |
| 2026-12-28 | P5-C01 starts with a spike of our training step and memory guard. Tracer command and trial scoring added. Run-record tests moved to P7-C01. New P6-C09 memory test on the real lines gates run 1. Dependencies of P8-C01 and P8-C08 declared. P8-C08 adds a dress rehearsal. P8-C09 adds the final-test notebook entry. Wiring rows corrected (`lab.similarity`, `lab.seal`, `lab.trainchild`, `lab.prompt.render_chat`). Time estimate replaced by the spike's measurement and a 10-hour ceiling | Design review 002, themes T1, T6, T14 to T16 | owner/AI |

---

*Developed using the Grounded Vibe Methodology*
