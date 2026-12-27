# AI Act Lab — Training and Measurement Spec (Slice 2)

**Date:** 2026-12-27
**Status:** approved by the owner, 2026-12-27
**Scope:** every slice 2 requirement, R2-TD-1 to R2-LG-4. Conventions: `specs/cross-cutting.md` (slice 1) and `specs-002/cross-cutting.md`.

*What each new tool is responsible for, what goes in and out of it, the rules it enforces, and which tests prove it.*

## Expert Panel

| Expert | Work | Role in This Document |
|---|---|---|
| George Fairbanks | *Just Enough Software Architecture* | Most design where a silent error would fake the result: leakage, sealing, the selection rule, the verdicts |
| Martin Kleppmann | *Designing Data-Intensive Applications* | One-way data flow; each derived fact has one owner |
| Yizhong Wang et al. | *Self-Instruct* | Near-copy filtering by word overlap; removal counts per batch |
| Sayash Kapoor & Arvind Narayanan | *Leakage and the Reproducibility Crisis* | Train, choose and test on separate data; the test set sealed in code |
| Evan Miller | *Adding Error Bars to Evals* | Intervals and the paired comparison, reused from slice 1 |
| Yonatan Geifman & Ran El-Yaniv | *Selective Classification* | Answered-case accuracy and coverage in the selection rule |
| Zorik Gekhman et al. | *Fine-Tuning on New Knowledge* | Saved copies along the way; an earlier copy may be better |
| Michael Feathers | *Working Effectively with Legacy Code* | New behaviour added at seams in slice 1's runner and evaluation, not by copying them |

## Architecturally Significant Requirements

| ASR | Source | Design response |
|---|---|---|
| Nothing trained on or tuned to the test set | R2-TD-8, R2-TR-8, R2-TS-3 to R2-TS-6 | Near-copy check (ADR-014); sealing in the runner and evaluation, with a use record (ADR-018) |
| The adapter is chosen by a fixed rule | R2-TR-6 | One function, its text committed before any score, its input the table of scored copies (ADR-019) |
| Scored exactly as the exam | R2-TR-5, R2-TS-5 | Slice 1's runner gains an adapter option; nothing else changes (ADR-020) |
| Verdicts agree with their numbers | R2-ME-2 | One verdict function, tested by decision table and property (ADR-021) |
| Claude never reads gold or test text while writing examples | R2-TD-3, R2-TD-8 | Checks print case IDs and numbers only, never another set's text |

## Data flow

One direction; each step reads files and writes new ones; each derived fact has one owner.

```
sectors.toml + gold ──> examples sectors ──> gold finance share (number only)
Claude writes batch-NN.jsonl ──> examples check ──> batch report (removals by reason)
batch + near-copy.toml + gold ──> examples check (near-copy) ──> leakage pairs (ids and scores only)
batch ──> examples sample ──> spot-check sheet ──owner──> examples spotcheck ──> accept | rewrite | stop
5 accepted batches ──> examples freeze ──> train-v1.jsonl + meta ──> work/train-v1/{train,valid}.jsonl
train lines + settings ──> train memory-test ──> notebook (peak, minutes per step)
train lines + settings + notebook prediction ──> train run ──> adapters/ + run.json + loss.csv
adapter copy ──> bakeoff run --adapter ──> outputs ──> evaluate ──> step-SSSS/metrics.json
all scored copies ──> select ──> selection.md (chosen copy)
Claude drafts test cases ──owner──> testset build ──> test-v1.jsonl (sealed) + leakage-test.md
chosen copy + untrained model + test-v1 ──> bakeoff run --final ──> use record + outputs ──> evaluate
both final metrics + paired + selection.md ──> final report ──> results/final/report.md
```

## ADR-014: Near-copy check by word-trigram overlap

**Context.** R2-TD-8, R2-TD-9, R2-TS-3. The check must catch lightly edited copies, run without Claude reading the other set, and use one threshold fixed before batch 1.
**Options.** (1) Word-trigram Jaccard overlap; (2) character n-grams; (3) embedding similarity with a model.
**Decision.** Option 1. Each text is lower-cased, punctuation removed and split into words; its set of consecutive word triples is compared by Jaccard overlap (shared triples over all distinct triples). Identical texts score 1; two empty texts score 1; an empty and a non-empty text score 0. Threshold 0.5, written to `data/train/near-copy.toml` and committed before batch 1. Changing 3 words of a 120-word case leaves an overlap near 0.85; independently written cases on the same topic typically score under 0.15.
**Consequences.** Standard library only and symmetric by construction. It catches edited copies, not paraphrases written from memory; that limit is stated in the final report (requirements assumption). Reports list case IDs and scores, never the text of a gold or test case.

## ADR-015: Sector check by keyword list

**Context.** R2-TD-3, owner decision D-S2-15: the examples' finance share must match the gold set's, measured by a script.
**Decision.** `data/train/sectors.toml` maps each sector to a keyword list (whole words, case-insensitive). A text belongs to every sector whose keywords it contains. The finance share is the share of texts that belong to finance. The same function runs on gold descriptions and on example descriptions; for gold it prints only the share. The eight-sector rule counts each example's `sector` field, set by Claude when writing.
**Consequences.** Crude but identical on both sides, so the comparison is fair. The keyword list is committed before the gold share is first measured.

## ADR-016: Batches, spot-checks and the stop rule

**Decision.**
- `examples check --batch N` validates every line: the answer record (slice 1 `validate`), 60 to 200 words, no date (`contains_date` on description and record), tags from the vocabulary, a known group and sector, the delimiter rule from slice 1. Near-copies against gold and within all batches so far are removed, keeping the earlier example. It writes the batch report: written, kept, removed by reason (format, length, date, near-copy), and the closest gold pair.
- `examples sample --batch N` draws 10 ids with a recorded seed and writes a sheet (`id, description, record, verdict, note`).
- `examples spotcheck --batch N` reads the owner's verdicts (`right` or `wrong`). 0 or 1 wrong: accepted. 2 or more: rewrite needed; after the rewrite a fresh sample excludes the first 10 ids. A second failure sets the batch to `stopped`, and `check`, `sample` and `freeze` refuse that batch until the owner's decision is recorded in its spot-check file.

## ADR-017: Freezing the training set

**Decision.** `examples freeze` refuses unless all five batches are accepted, there are exactly 500 examples, the mix holds (R2-TD-2), the finance share is within 10 points (R2-TD-3), at least 20 carry planted instructions (R2-TD-6), and no example is a near-copy of gold or of another example. It also refuses any line whose `never_train` is true or whose id has a gold (`GC-`) or test (`T-`) prefix. It splits 450 and 50 by group with seed 2611, allocating the 50 by largest remainder so each group keeps its share; writes `train-v1.jsonl` and its meta; and builds the training lines under `work/` per cross-cutting ADR-011, refusing any line longer than the maximum sequence length.
**Consequences.** Freezing is the only way a training set comes into being; a changed example means a new version and fingerprint (R2-TD-12).

## ADR-018: The test set is sealed in code

**Context.** R2-TR-8, R2-TS-4, R2-TS-5. A rule people must remember is a rule that fails.
**Decision.** The test set is built by `testset build`, which reuses slice 1's gold check and build (same sheet, same rules, `T-` ids) and writes `sealed: true` in its meta. `bakeoff run` and `evaluate` refuse a sealed file unless given `--final`. `--final` requires that `results/training/selection.md` names the chosen copy and that its adapter hash matches, and it appends an entry (date, model, adapter hash, test-set hash, reason) to `data/test/use-record.jsonl`. A second `--final` scoring of the same model is refused unless `--rescore-reason` is given and the adapter, test-set and settings fingerprints are unchanged. The near-copy check may read the test set at any time; it writes no scores and is not a use.
**Consequences.** Scoring the test set early takes deliberate effort and leaves a record.

## ADR-019: The selection rule as one function

**Decision.** `lab.select.choose(table) -> Choice` takes rows of `(run, step, answered, answered_accuracy, tier_accuracy, adapter_sha256)` drawn from the scored copies' `metrics.json`. Eligible copies answer at least 75 of 100. The highest answered-case accuracy wins; ties go to the smaller step, then the smaller run number. If no copy is eligible, the highest tier accuracy wins with the same ties, and the choice is flagged. The result does not depend on row order. Its plain-English text is `docs/training/selection-rule.md`; `python -m lab.select` refuses to run if that file's first commit is later than the first commit of any scored copy, then writes `results/training/selection.md`: the table, the chosen copy and its gold scores, labelled as development scores.

## ADR-020: Scoring a saved copy reuses the runner

**Decision.** `bakeoff run` gains `--adapter <folder>` and `--out <folder>`, passed to the existing generator (which already accepts an adapter path), with the adapter hash written to the scored copy's `run.json`. `python -m lab.train score --run NNN` scores each saved copy of a run in turn into `results/training/run-NNN/step-SSSS/` and then runs `evaluate` on it. A run becomes `counted` when its first copy is scored. Every other exam condition is slice 1's.
**Consequences.** One scoring path for the bake-off, the runs and the final test, so their numbers are comparable.

## ADR-021: Training runs, counting and the notebook

**Decision.**
- `train memory-test` runs 10 steps on the 10 longest lines with the planned settings and writes the peak memory and minutes per step to the notebook.
- `train run --run NNN --learning-rate X [--repeat-of MMM]` refuses if: a notebook entry for the run lacks the owner's prediction; four runs are already counted; runs 1 to 3 differ from the ADR-010 settings in anything but the learning rate; the memory-relevant settings (layers, rank, batch size, maximum sequence length) match no passing memory test; or `--repeat-of` names a counted run, or a run already repeated once. Run 4 must state its single change and reason in its notebook entry.
- It runs `mlx-lm` as a child process, writes `loss.csv` from the report lines, stops at a peak over 6.5 GB, hashes each saved copy, and writes `run.json` throughout.

## ADR-022: The final report and its verdicts

**Decision.** `python -m lab.final` reads the two final scored folders, the paired comparison, `selection.md` and the use record, and writes `results/final/report.md`:
- The adapter and the untrained model, every slice 1 measure with its Wilson interval, and the paired difference in tier accuracy with its bootstrap interval (EV-7).
- `verdict(value, low, target) -> "met" | "met, not proven" | "not met"` for answered-case accuracy (0.90) and share answered (0.75): met when value ≥ target and low ≥ target; met, not proven when value ≥ target and low < target; otherwise not met. For the gain: met when the paired interval's low end is above zero, otherwise not met.
- Review behaviour on review and other cases; the share of usable hand-offs (a valid review reason and at least one valid article), listing each failure by case ID; citation validity.
- The chosen copy's gold scores under a heading naming them development scores.
- An evidence table: every figure with the committed file it comes from, and the adapter hash.
- Limits: the near-copy check catches edited copies, not paraphrases; scoring is repeatable, training is not guaranteed bit-identical.
`python -m lab.articles check <record.json>` names every cited article that is not in `articles.json`, or says all citations are valid (R2-ME-6).

## Components

Interfaces are contracts; no bodies.

| Module | Commands and functions | Requirements |
|---|---|---|
| `lab/examples.py` | `check`, `sample`, `spotcheck`, `sectors`, `freeze`; `trigram_jaccard(a, b) -> float`, `finance_share(texts) -> float`, `split(examples, seed) -> (train, valid)`, `build_lines(examples, prompt) -> list[dict]` | R2-TD-1 to R2-TD-12 |
| `lab/train.py` | `memory-test`, `run`, `score`, `status`; `RunRecord` dataclass per cross-cutting contract | R2-TR-1 to R2-TR-5, R2-TR-7, R2-LG-1, R2-LG-2 |
| `lab/select.py` | `choose(table) -> Choice`; `python -m lab.select` | R2-TR-6 |
| `lab/testset.py` | `check`, `build`, `leakage`; `is_sealed(path) -> bool`; `record_use(...)` | R2-TS-1 to R2-TS-6, R2-TR-8 |
| `lab/final.py` | `verdict(...)`, `python -m lab.final` | R2-ME-1 to R2-ME-5, R2-ME-7, R2-ME-8 |
| `lab/articles.py` (extended) | `python -m lab.articles check` | R2-ME-6 |
| `lab/bakeoff.py`, `lab/evaluate.py` (extended) | `--adapter`, `--out`, `--final`, `--rescore-reason`; sealed-file refusal | R2-TR-5, R2-TS-5, R2-TR-8 |
| `lab/closure.py` (extended) | reads both implementation guides; checks slice 2 chunks' learning entries and wiring rows | R2-LG-3 |

## Integration points

- `records`, `articles`, `stats` and `evaluate` are reused unchanged in behaviour; `bakeoff` and `evaluate` gain options only.
- `examples` reads the exam prompt by its sha256 pinned in slice 1, so a prompt change is detected.
- `testset` calls slice 1's `gold` checks with a different id prefix and spread file, so the two can never drift.

## Error handling and edge cases

- Every refusal names the file, the rule and what would make it pass (slice 1 convention).
- A crashed or killed training child leaves `run.json` with status `crashed` or `stopped-memory` and no `counted` flag.
- A copy whose scoring crashes is re-scored; scoring the gold set is not limited.
- Zero eligible copies is a valid outcome (ADR-019 fallback), not an error.

## Testing strategy

| Component | Test cases |
|---|---|
| `examples` | TC-R2-TD-1-01 to TC-R2-TD-12-02 (fixture batches of a few lines; the 500-count tests use a generated fixture) |
| `train` | TC-R2-TR-1-01 to TC-R2-TR-4-03, TC-R2-TR-7-01 to TC-R2-TR-7-03, TC-R2-LG-1-01, TC-R2-LG-1-02, TC-R2-LG-2-01 (a stub child that prints report lines; one real memory test) |
| `bakeoff` and `evaluate` extensions | TC-R2-TR-5-01 to TC-R2-TR-5-04, TC-R2-TR-8-01 to TC-R2-TR-8-04 |
| `select` | TC-R2-TR-6-01 to TC-R2-TR-6-06 |
| `testset` | TC-R2-TS-1-01 to TC-R2-TS-6-02 |
| `final`, `articles` | TC-R2-ME-1-01 to TC-R2-ME-8-02 |
| `closure` | TC-R2-LG-3-01, TC-R2-LG-3-02 |
| owner guide | TC-R2-LG-4-01, TC-R2-LG-4-02 |

## Changelog

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-27 | First version | Slice 2 requirements and test cases approved | owner/AI |

---

*Developed using the Grounded Vibe Methodology*
