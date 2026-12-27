# AI Act Lab — Implementation Guide (Slice 2)

**Date:** 2026-12-27
**Status:** approved by the owner, 2026-12-27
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
| P5-C01 Tracer: train, save, score; memory test | slice 1 | all | none |
| P6-C01 Example checks and near-copy filter | P5-C01 | P6-C02, P6-C03, P8-C01 | none |
| P6-C02 Spot-check flow | P6-C01 | P6-C04 | P6-C03 |
| P6-C03 Mix, sector and freeze tooling | P6-C01 | P6-C04 | P6-C02 |
| P6-C04 to P6-C08 Batches 1 to 5 (P6-C08 ends with the freeze) | P6-C02, P6-C03, then each previous batch | P7-C03, P8-C02 | P7-C01, P7-C02 |
| P7-C01 Run machinery | P5-C01 | P7-C03 | P6 batches |
| P7-C02 Selection rule | P5-C01 | P7-C03 (rule committed before any score), P7-C07 | P6 batches |
| P7-C03 to P7-C05 Runs 1 to 3 (owner) | P6-C08, P7-C01, P7-C02 | P7-C06 | P8-C02 to P8-C08 |
| P7-C06 Run 4 (owner, one change) | P7-C05 | P7-C07 | P8 drafting |
| P7-C07 Choose the adapter | P7-C06 | P8-C09 | P8 drafting |
| P8-C01 Test-set tooling and sealing | P6-C01 | P8-C02, P8-C09 | P6 batches, P7 |
| P8-C02 to P8-C06 Test batches 1 to 5 (owner judges) | P6-C08 (freeze), P8-C01 | P8-C07 | P7 runs |
| P8-C07 Build and seal the test set | P8-C06 | P8-C09 | P7 runs |
| P8-C08 Final-report tooling | P5-C01 | P8-C09 | P6, P7 |
| P8-C09 Owner runs the final test | P7-C07, P8-C07, P8-C08 | P8-C10 | none |
| P8-C10 End-to-end closure, slices 1 and 2 | P8-C09 | slice 3 | none |

```
Track A (tools):  P5-C01 ─> P6-C01 ─┬─> P6-C02 ─┐
                                     └─> P6-C03 ─┴─> P6-C04..C08 (5 batches, freeze) ─┐
                  P5-C01 ─> P7-C01, P7-C02 ───────────────────────────────────────────┴─> P7-C03..C06 (4 runs) ─> P7-C07 ─┐
Track B (test):   P6-C01 ─> P8-C01 ───────── after freeze ─> P8-C02..C06 (5 test batches) ─> P8-C07 ───────────────────────┤
                  P5-C01 ─> P8-C08 (report tooling) ──────────────────────────────────────────────────────────────────────┴─> P8-C09 ─> P8-C10
```

**Critical path:** P5-C01 → P6-C01 → P6-C02 → P6-C04 to P6-C08 → P7-C03 to P7-C06 → P7-C07 → P8-C09 → P8-C10. The four training runs are the longest stretch (each roughly 2 to 6 hours of machine time, to be measured by P5-C01, plus about 25 minutes to score three copies). The test set is drafted and judged while the runs train.

## Wiring matrix

| Entry point | Consumed modules | Wiring chunk | Demanded by |
|---|---|---|---|
| `python -m lab.train memory-test` | `lab.examples.build_lines`, `mlx-lm` lora child process, run-record writer | P5-C01 | P5-C01 (TC-R2-TR-2-01, TC-R2-TD-7-01) |
| `python -m lab.bakeoff run --adapter --out` | existing generator with adapter path, `lab.evaluate` | P5-C01 | P5-C01 (TC-R2-TR-5-04) |
| `python -m lab.examples check` / `sample` / `spotcheck` / `sectors` / `freeze` | `lab.records.validate`, `lab.records.contains_date`, `lab.examples.trigram_jaccard`, `finance_share`, `split`, `build_lines` | P6-C01, P6-C02, P6-C03 | P6-C04 (the first batch must be checkable) |
| `python -m lab.train run` / `score` | frozen training-set meta, `lab.bakeoff run --adapter`, `lab.evaluate` | P7-C01 | P7-C03 (the owner's run 1) |
| `python -m lab.select` | `lab.select.choose`, scored copies' `metrics.json` | P7-C02 | P7-C07 (TC-R2-TR-6-01) |
| `python -m lab.testset check` / `build` / `leakage` | `lab.gold` checks, `lab.examples.trigram_jaccard` | P8-C01 | P8-C02 (the first test batch must be checkable) |
| `python -m lab.bakeoff run --final`, `python -m lab.evaluate --final` | `lab.testset.is_sealed`, `lab.testset.record_use` | P8-C01 | P8-C01 (TC-R2-TR-8-02); P8-C09 (the owner's final test) |
| `python -m lab.final` | `lab.final.verdict`, `lab.stats`, `lab.evaluate` paired mode | P8-C08 | P8-C09 (the final report) |
| `python -m lab.articles check` | `lab.articles.is_valid` | P8-C08 | P8-C08 (TC-R2-ME-6-01) |
| `python -m lab.closure` | every entry point above and slice 1's, in a fresh clone | P8-C10 | P8-C10 (TC-R2-LG-3-01) |
| `lab.examples.trigram_jaccard` | (shared: examples, testset) | P6-C01 | P6-C01 (TC-R2-TD-8-01) |

## Build Phases

The first user-facing chunk, P5-C01, is a thin end-to-end slice: build a training line, train a few steps, save a copy, and score it with the real runner. Every chunk's done-criteria: tests green, a learning-log entry (lesson, recap, check questions), the README and stats refreshed at milestones, and a commit through the guard.

### Phase 5 — Tracer: train, save and score

**P5-C01 Tracer and memory test (Claude about 3 hours; owner about 45 minutes).** Adds `work/` to `.gitignore`. Twelve fixture examples written for tests only (never training data). `examples.build_lines` per cross-cutting ADR-011, with the token-equality test against the runner's prompt (records which line format holds). `train memory-test` per ADR-012 and ADR-021 (a stub child for unit tests). `bakeoff run --adapter --out`. The owner runs the memory test on the 10 longest fixture lines, then a 20-step tracer run, and Claude scores its copy on 5 gold cases with `--limit 5` into `work/`. Notebook entry for the memory test, with minutes per step, which replaces the 2-to-6-hour estimate. Learning entry: the guide to reading a run (R2-LG-4). Tests: TC-R2-TD-7-01, TC-R2-TD-7-02, TC-R2-TR-1-01 to TC-R2-TR-1-03, TC-R2-TR-2-01 to TC-R2-TR-2-03, TC-R2-TR-5-04, TC-R2-LG-4-01, TC-R2-LG-4-02. *If memory fails at 4 layers, stop here and bring the owner the shorter-prompt option (ADR-012).*

### Phase 6 — Training examples

**P6-C01 Example checks and near-copy filter (about 3 hours).** `data/train/near-copy.toml` (threshold 0.5) and `data/train/sectors.toml` committed first; `examples check` and the batch report; `trigram_jaccard`; the gold finance share printed by `examples sectors --gold`. Tests: TC-R2-TD-1-01 to TC-R2-TD-1-04, TC-R2-TD-3-04, TC-R2-TD-4-01 to TC-R2-TD-4-03, TC-R2-TD-5-01 to TC-R2-TD-5-03, TC-R2-TD-6-02, TC-R2-TD-8-01 to TC-R2-TD-8-04, TC-R2-TD-9-01 to TC-R2-TD-9-03.

**P6-C02 Spot-check flow (about 1 hour).** `examples sample` and `spotcheck`, with the stop rule. Tests: TC-R2-TD-10-01 to TC-R2-TD-10-04.

**P6-C03 Mix, sector and freeze tooling (about 2 hours).** A running mix report after each batch; `examples freeze` per ADR-017, including the never-train refusal. Tests: TC-R2-TD-2-01 to TC-R2-TD-2-04, TC-R2-TD-3-01 to TC-R2-TD-3-03, TC-R2-TD-6-01, TC-R2-TD-11-01 to TC-R2-TD-11-03, TC-R2-TD-12-01, TC-R2-TD-12-02, TC-R2-TS-4-02.

**P6-C04 to P6-C08 Batches 1 to 5 (Claude about 45 minutes each; owner about 10 minutes each).** Claude writes 100 examples per batch to the running mix, without reading gold or test text; `examples check`; the owner checks 10; P6-C08 ends with `examples freeze` and the leakage and sector reports.

### Phase 7 — Training runs

**P7-C01 Run machinery (about 3 hours).** `train run` with every ADR-021 refusal, counting and repeats, the prediction check, `loss.csv`; `train score` over each saved copy. Tests: TC-R2-TR-3-01 to TC-R2-TR-3-06, TC-R2-TR-4-01 to TC-R2-TR-4-03, TC-R2-TR-5-01 to TC-R2-TR-5-03, TC-R2-TR-7-01 to TC-R2-TR-7-03, TC-R2-LG-1-01, TC-R2-LG-1-02, TC-R2-LG-2-01.

**P7-C02 Selection rule (about 1.5 hours).** `docs/training/selection-rule.md` committed, then `lab.select` per ADR-019. Must be committed before P7-C03's first score. Tests: TC-R2-TR-6-01 to TC-R2-TR-6-06.

**P7-C03 to P7-C05 Runs 1 to 3 (owner; machine time measured in P5-C01).** Learning rates 5e-5, 1e-4, 2e-4. For each: the owner writes a prediction, runs the given command, and watches; Claude scores the three copies; a notebook entry.

**P7-C06 Run 4 (owner).** After runs 1 to 3, Claude brings the owner options for the one change, with a recommendation; the owner chooses and runs it.

**P7-C07 Choose the adapter (about 15 minutes).** `python -m lab.select`; the owner reads `selection.md`.

### Phase 8 — Test set and the final result

**P8-C01 Test-set tooling and sealing (about 3 hours).** `testset check`, `build`, `leakage`; the sealed-file refusal in `bakeoff run` and `evaluate`; `--final`, `--rescore-reason`; the use record. Tests: TC-R2-TR-8-01 to TC-R2-TR-8-04, TC-R2-TS-1-01 to TC-R2-TS-1-03, TC-R2-TS-2-01, TC-R2-TS-3-01, TC-R2-TS-3-02, TC-R2-TS-4-01, TC-R2-TS-4-03, TC-R2-TS-5-01 to TC-R2-TS-5-03, TC-R2-TS-6-02.

**P8-C02 to P8-C06 Test batches 1 to 5 (Claude about 40 minutes each in a separate session; owner 40 to 60 minutes each).** Only after the freeze (R2-TS-2). Claude drafts 20 cases to the gold spread; the owner judges every hard case, as for gold. Tests: TC-R2-TS-2-02.

**P8-C07 Build and seal the test set (about 20 minutes).** `testset build`, then the leakage report against training and gold.

**P8-C08 Final-report tooling (about 3 hours).** `lab.final` per ADR-022 with fixture metrics, and `articles check`. Tests: TC-R2-ME-1-01 to TC-R2-ME-8-02, TC-R2-TS-6-01.

**P8-C09 The final test (owner about 30 minutes; machine about 20 minutes).** The owner scores the untrained model and the chosen adapter on the sealed test set with `--final`, then runs `python -m lab.final`. The result is published as measured.

**P8-C10 End-to-end closure, slices 1 and 2 (about 2 hours).** `lab.closure` reads both implementation guides, checks every slice 2 chunk's learning entry and wiring row, and re-runs the slice 2 entry points from a fresh copy (a short training run on fixture lines, a scoring with an adapter, the selector, the final report from committed metrics). Tests: TC-R2-LG-3-01, TC-R2-LG-3-02.

## Claude-specific chunking

- Each chunk loads this guide, both cross-cutting specs, and its section of `training-and-measurement.md`.
- Example batches and test batches are written in separate sessions (R2-TS-2); the test-drafting session never opens `data/train/`.
- A chunk over about 3 hours is split by data, not by operation.

## Test co-location

Tests are written inside each chunk, first, and named by TC ID (for example `test_tc_r2_tr_6_01_most_accurate_eligible_copy`). No chunk ends red.

## Parallel work

- While the owner checks example batches, Claude builds P7-C01, P7-C02, P8-C01 and P8-C08: separate modules, no shared files.
- While runs train, the test set is drafted and judged (after the freeze). Only one writer touches any file at a time; `bakeoff.py` and `evaluate.py` are changed in P5-C01 and P8-C01 only, never in parallel.

## Integration closure

P8-C10 runs slices 1 and 2 end to end from a clean checkout and checks every wiring row in both guides. Nothing is left to be wired later.

## Next step

`/gvm-design-review` on these specs (mandatory before building); then `/gvm-build` starts at P5-C01.

## Changelog

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-27 | First version. Starts at P5 to avoid collision with slice 1's build phases P1 to P4 | Slice 2 specs | owner/AI |

---

*Developed using the Grounded Vibe Methodology*
