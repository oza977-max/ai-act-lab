# AI Act Lab — Training and Measurement Spec (Slice 2)

**Date:** 2026-12-27
**Status:** approved by the owner, 2026-12-27; revised after design review 002 (owner triage 2026-12-28)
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
| Nothing trained on or tuned to the test set | R2-TD-8, R2-TR-8, R2-TS-3 to R2-TS-6 | Near-copy check, enforced (ADR-014, ADR-018); seal recognised by content in the shared case loader, with a use record written only by the runner (ADR-018); training data locked once test drafting starts (ADR-017) |
| The adapter is chosen by a fixed rule | R2-TR-6 | One function, its text and code committed and stamped into every scored copy (ADR-019) |
| Scored exactly as the exam | R2-TR-5, R2-TS-5 | Slice 1's runner gains adapter, output and case-file options; nothing else changes (ADR-020) |
| Training fits in 8 GB and in a night | R2-TR-1, R2-TR-2 | Our own training step and memory guard (cross-cutting ADR-023), measured on real lines (ADR-021) |
| Verdicts agree with their numbers | R2-ME-2 | One verdict function, tested by decision table and property (ADR-022) |
| Claude never reads gold or test text while writing examples | R2-TD-3, R2-TD-8 | Checks print case IDs and numbers only, never another set's text; separate sessions, stated in the report as a procedural control |

## Data flow

One direction; each step reads files and writes new ones; each derived fact has one owner.

```
sectors.toml + gold ──> examples sectors ──> gold finance share (number only)
Claude writes batch-NN.jsonl ──> examples check ──> batch report (removals by reason) ──> top up to 100 kept
batch + near-copy.toml + gold + earlier batches ──> examples check ──> leakage pairs (ids and scores only)
batch ──> examples sample ──> spot-check sheet ──owner──> examples spotcheck ──> accept | rewrite | stop
5 accepted batches ──> examples freeze ──> train-v1.jsonl + meta
train-v1 + exam prompt ──> train memory-test (real lines) ──> memory-test-NN.json + notebook
train-v1 + exam prompt + settings + notebook prediction ──> train run (rebuilds work/ lines) ──> adapters/ + run.json + loss.csv
adapter copy ──> bakeoff run --adapter ──> outputs ──> evaluate ──> step-SSSS/metrics.json
all scored copies ──> select ──> selection.json + selection.md
Claude drafts test batches ──> testset check (near-copies refused) ──owner──> testset build ──> test-v1.jsonl + hashes (sealed)
untrained model, then chosen copy + test-v1 ──> bakeoff run --final --gold ──> use record + outputs ──> evaluate --final
both final metrics + selection.json + use record ──> final ──> paired.json + results/final/report.md
```

## ADR-014: Near-copy check by word-trigram overlap

**Context.** R2-TD-8, R2-TD-9, R2-TS-3. The check must catch lightly edited copies, run without Claude reading the other set, and use one threshold fixed before batch 1.
**Options.** (1) Word-trigram Jaccard overlap; (2) character n-grams; (3) embedding similarity with a model.
**Decision.** Option 1, in the leaf module `lab/similarity.py`, used by both `examples` and `testset`. Each text is lower-cased, punctuation removed and split into words; its set of consecutive word triples is compared by Jaccard overlap (shared triples over all distinct triples). Identical texts score 1; two empty texts score 1; an empty and a non-empty text score 0. Threshold 0.5, written to `data/train/near-copy.toml` and committed before batch 1. Changing 3 words of a 120-word case leaves an overlap near 0.85; independently written cases on the same topic typically score under 0.15.
**Consequences.** Standard library only and symmetric by construction. It catches edited copies, not paraphrases written from memory; that limit is stated in the final report (requirements assumption). Reports list case IDs and scores, never the text of a gold or test case.

## ADR-015: Sector check by keyword list

**Context.** R2-TD-3, owner decision D-S2-15: the examples' finance share must match the gold set's, measured by a script.
**Decision.** `data/train/sectors.toml` maps each sector id to a keyword list (whole words, case-insensitive). The sector ids are fixed: `finance`, `health`, `employment`, `education`, `public-services`, `law-enforcement-justice`, `migration-border`, `retail-consumer`, `transport-infrastructure`, `media-online`, `other`. A text belongs to every sector whose keywords it contains. The finance share is the share of texts that belong to `finance`. The same function runs on gold descriptions and on example descriptions; for gold it prints only the share. The eight-sector rule counts each example's `sector` field, set by Claude when writing, with `other` not counted towards the eight.
**Consequences.** Crude but identical on both sides, so the comparison is fair. The keyword list is committed before the gold share is first measured.

## ADR-016: Batches, spot-checks and the stop rule

**Decision.**
- `examples check --batch N` validates every line:
  - the answer record (slice 1 `validate`), plus a slice 2 rule: a needs-human-review record must cite at least one article (R2-TD-4);
  - 60 to 200 words, and a rendered line within the fixed length ceiling;
  - no date (`contains_date` on description and record);
  - tags from the vocabulary, a known group and sector id, and the delimiter rule from slice 1.

  Near-copies against gold, and within all batches so far, are removed; the earlier example is kept. Lines past the hundredth good one are removed as surplus. `check` never edits the batch file: a removed line stays in it, and its replacement is a new line with a new id, so written always equals kept plus removed. This covers topping up. After a spot-check, a corrected line is changed in place and the change is recorded in the spot-check file; a rewritten batch gets a new file, and the rejected one is kept beside it as `batch-NN.rejected-R.jsonl`, where R is the number of the draw it failed (built in P6-C02). The batch report gives: written, kept, removed by reason (malformed, review-without-article, length, date, near-copy, surplus; the first that applies), and the closest gold pair.
- **Top-up.** Claude writes replacements until 100 are kept, re-running `check`, before any sample is drawn.
- `examples sample --batch N` draws 10 ids with a recorded seed and writes a sheet (`id, description, record, verdict, cause, note`).
- `examples spotcheck --batch N` reads the owner's verdicts (`right` or `wrong`) and, for a wrong one, its cause.
  - **0 or 1 wrong:** accepted. The one wrong example is corrected, and the correction is recorded in the spot-check file, without re-sampling.
  - **2 or more wrong:** a rewrite is needed. After the rewrite a fresh sample excludes the first 10 ids.
  - **A second failure** sets the batch to `stopped`. `check`, `sample` and `freeze` refuse that batch until the owner's decision is recorded in its spot-check file.

## ADR-017: Freezing the training set

**Decision.** `examples freeze` refuses unless every one of these holds:
- all five batches are accepted, and there are exactly 500 examples;
- the mix holds (R2-TD-2), and at least eight sectors are present;
- the finance share is within 10 points of gold's (R2-TD-3);
- at least 20 examples carry `hidden-instruction` (R2-TD-6);
- no example is a near-copy of gold or of another example;
- no line has `never_train` true, or an id with a gold (`GC-`) or test (`T-`) prefix.

It then:
- splits 450 and 50 by group with seed 2611, allocating the 50 by largest remainder so each group keeps its share;
- writes `train-v1.jsonl` and its meta: version, sha256, split seed, counts, prompt sha256, and the length ceiling (cross-cutting ADR-010).

Lines are not built here: `train run` builds them itself (cross-cutting ADR-024).

**Lock (T11).** Once any test batch is committed, `freeze` refuses a new training-set version in this round, so run 4's one change cannot be new or edited examples.
**Consequences.** Freezing is the only way a training set comes into being; a changed example means a new version and fingerprint (R2-TD-12).

## ADR-018: The test set is sealed in code

**Context.** R2-TR-8, R2-TS-3 to R2-TS-6. A rule people must remember is a rule that fails. Design review 002 (T3, T4, T11) showed a flag in a side file fails open.

**Decision: drafting and building.**
- `testset check --batch N` reuses slice 1's gold checks, refactored with named parameters: id pattern (`T-`), file stem (`test-v`), spread and quotas (cross-cutting tag vocabulary). Near-copies against training and gold are refused at each batch, not only at the end.
- `testset build` refuses unless:
  - all five batches are owner-judged, and no near-copy is present;
  - the training set is frozen and committed.

  It writes `test-v1.jsonl`, its meta (with `sealed: true`), `test-v1.hashes.txt` and a passing leakage report bound to the test, training and gold hashes.

**Decision: recognising the seal.** The leaf module `lab/seal.py` provides `is_sealed(cases)`. It is called inside the one case loader that `bakeoff` (including its child-run command) and `evaluate` both use. A case file is sealed if either of these holds, whatever its name and whatever its meta says:
- it holds any `T-` id;
- any description's normalised sha256 is in a committed `data/test/*.hashes.txt`.

A sealed file is refused unless `--final` is given.

**Decision: the final scoring (runner only).** `bakeoff run --final --gold data/test/test-v1.jsonl [--adapter step-folder]` refuses unless:
- the test set and its passing leakage report are committed and unchanged;
- with an adapter: `selection.json` is committed, `lab.select.choose` recomputed on its table gives the same copy, and the adapter's fingerprint matches it;
- the use record holds no `finished` entry for this test-set hash and this `adapter_sha256` (`none` for the untrained model), and no more than one earlier attempt. At most one untrained and one adapter scoring are allowed per test-set hash, ever. A later round's new adapter needs a new test set (R2-TS-6).

**The use record.** The runner appends `started` (with the settings, prompt and code fingerprints) before the first case, and `finished` or `failed` after the last. A `started` entry with no `finished` or `failed` after it (a killed run) counts as `failed`. A failed attempt allows exactly one retry, with the same fingerprints (N3).

**Evaluation.** `evaluate --final` writes no use entry; it checks that a matching `finished` entry exists.

**Re-scoring (T3, N3).** A re-score is allowed only for a scoring fault, through `evaluate --final --rescore --reason "..."`. It re-evaluates the saved outputs into a new folder, without generating again, and is the one case where the evaluation writes to the use record: a `rescore` entry with the reason and the code commit before and after. The final report publishes both numbers.

**The near-copy check** may read the test set at any time. It writes no scores and is not a use.

**Rehearsal mode (N2).** Every test-set command takes `--rehearsal`. It reads and writes only under `work/rehearsal/`: the case file, fingerprint file, use record and selection, all never committed. A rehearsal case file is a copy of gold with `T-` ids; its near-copy check against gold is skipped and the report says so. The seal reads fingerprints only from committed `data/test/*.hashes.txt`, so rehearsal fingerprints never seal the real gold set. The rehearsal's selection names whichever copy it is given, and its result is marked rehearsal everywhere.
**Consequences.** Scoring the test set early, twice, or with a second adapter is refused by code and leaves a record. The dress rehearsal (implementation guide P8-C08) runs this whole path in rehearsal mode.

## ADR-019: The selection rule as one function

**Decision.**
- `lab.select.choose(table) -> Choice` takes the rows defined by the cross-cutting selection contract (each field's source in `metrics.json` and `run.json` is named there).
- Eligible copies answer at least 75 of 100. The highest answered-case accuracy wins; ties go to the smaller step, then the earlier run. A repeat takes the place of the run it repeats (101 is ordered as 001), and a selection test covers it.
- If no copy is eligible, the highest tier accuracy wins with the same ties, and `fallback` is true. A null answered-case accuracy sorts last.
- The result does not depend on row order.

**Guarding the rule (T9).**
- `train score` refuses unless `docs/training/selection-rule.md` and `lab/select.py` are committed and unchanged. It stamps both sha256 values into each scored copy's `run.json`.
- `python -m lab.select` refuses if any scored copy carries different stamps, or if any counted run has an unscored copy.
- It writes `selection.json` (the source of truth) and `selection.md`. Both show the table, the chosen copy and its gold scores, labelled as development scores.
- Once a use-record entry exists, `selection.json` is frozen and `select` refuses to rewrite it.

## ADR-020: Scoring a saved copy reuses the runner

**Decision.**
- `bakeoff run` (and its child-run command) gains three options:
  - `--adapter <step-folder>`, passed to the existing generator, which already accepts an adapter path;
  - `--out <folder>`;
  - `--gold <case-file>`, defaulting to gold-v2. A test-set file needs `--final` (ADR-018). The meta keys `load_exam` reads (`sha256`, `guideline_version`, `gold_version`) are required of any case file.
- The scored copy's `run.json` records `adapter_sha256`, null for the untrained model. That field joins the compare tool's repeat keys and report headers, so an adapter run is never accepted as a repeat of an untrained one.
- `python -m lab.train score --run NNN` scores each saved copy of a run in turn into `results/training/run-NNN/step-SSSS/`, checking each fingerprint against `run.json`, and then runs `evaluate` on it.
- Every other exam condition is slice 1's.
- **Trial mode.** A `--limit` run writes under `work/` only, and `evaluate --trial` scores it as partial and marks it so. This is used by the tracer (P5-C01) and is never accepted as evidence.

**Consequences.** One scoring path for the bake-off, the runs and the final test, so their numbers are comparable.

## ADR-021: Training runs, counting and the notebook

**Decision.**
- **`train memory-test --lines fixture|frozen`** runs 10 steps at the length ceiling on the 10 longest lines, reporting every step. It runs through the training step and memory guard of cross-cutting ADR-023.
  - It refuses without a notebook entry whose header names it and carries the owner's prediction.
  - It writes `memory-test-NN.json` and a notebook result.
  - The `fixture` test (P5-C01) proves the mechanism; the `frozen` test (P6-C09) gates run 1. That run of 10 steps also includes one validation pass and one save.
- **`train tracer --steps 20 --save-every 10`** runs on fixture lines into `work/`. It is never counted and needs no prediction.
- **`train run --run NNN --learning-rate X [--change name=value] [--repeat-of MMM]`** refuses if:
  - the run's notebook entry is missing, uncommitted, or lacks a prediction;
  - the folder `results/training/run-NNN/` already exists;
  - four runs are counted, or any finished run with saved copies is unscored;
  - runs 1 to 3 differ from cross-cutting ADR-010 in anything but the learning rate;
  - run 4 gives more than one `--change`, or changes the training data, or its change does not match its notebook header;
  - the settings exceed the last passing `frozen` memory test (layers, rank or batch size above it, or a longer length);
  - `--repeat-of` names a counted run, a run that is itself a repeat, a run already repeated, or a finished run with saved copies.

  Counted runs are derived from the scored folders. A run that never reached a scored copy is not counted, and may be repeated once.
- **Running.** It rebuilds the lines under `work/` and records their hashes (cross-cutting ADR-024). It runs `lab/trainchild.py` under `caffeinate`, writes `loss.csv` from the child's JSON lines (`step, train_loss, val_loss, peak_memory_gb, seconds`), and applies the memory guard. It builds a step folder and records its fingerprint at each save, and writes `run.json` throughout. The loaded base model is checked against the pinned revision, and a mismatch is refused.

## ADR-027: Runs 1 to 3 as one queue (owner's decision)

**Context.** Owner decision D-S2-24. Runs 1 to 3 differ only in learning rate, which was fixed in advance, so nothing learned from one may change the next.

**Decision.** `python -m lab.train queue` runs 001 (5e-5), 002 (1e-4) and 003 (2e-4) in turn: train, then score its three saved copies, then start the next. The rates are fixed in the code, not typed. It calls the same code as `train run` and `train score`, so every ADR-021 refusal and the memory guard still apply.
- Before starting anything, it checks all three runs: each notebook entry is committed and carries the owner's own prediction, and `docs/training/selection-rule.md` and `lab/select.py` are committed and unchanged, by the same check `train score` uses (ADR-019). One failure refuses the whole queue.
- It stops at the first training or scoring that does not complete (memory, crash or the owner stopping it) and says which runs did not start. It never retries or changes a setting by itself.
- Started again, it skips a run that finished training and is fully scored, scores one that finished training but is not fully scored, and starts those not yet begun. A run that ended with no saved copy is repeated once with `train run --repeat-of`, under its own number plus 100 (101 repeats 001), so 004 always means run 4. The queue then counts the repeat in its place.
- If a run stopped early but had saved a copy, the queue scores nothing and refuses to continue until the owner decides. Scoring any copy makes the run count for good (R2-TR-3); leaving it unscored keeps the one repeat open. Once the run is scored (it counts and is skipped) or repeated under its number plus 100, the queue carries on.
- Run 4 is never queued: its one change is chosen after reading runs 1 to 3.

**Consequences.** The owner writes three predictions and starts the runs with one command (R2-LG-1, R2-LG-2). All three predictions come before any result, so none can be shaped by an earlier run.

## ADR-028: The judging page (owner's decision)

**Context.** Owner decision D-S2-25. For the gold set, the owner judged in a spreadsheet that showed Claude's draft answer beside the case. That is slow, and seeing an answer first can pull the judge towards it.

**Decision.** `python -m lab.testset judge --batch N` opens a local page showing one case at a time, with the guideline rules and answer buttons.
- Claude's draft answer is not sent to the page until the owner's first answer is saved. The page then shows both, and the owner keeps or changes their answer. The first answer is written once: the server refuses to change it, even after a reload.
- The review sheet stays the record. The page writes `data/test/review/batch-NN.csv`, with the first answer and the final answer in separate columns. `testset check` reads the final answer. A judged case records `decided_by: owner`.
- It shows the cases the owner must judge (R2-TS-2: boundary, Article 6(3), needs-human-review, or flagged as uncertain). Test drafts gain a required `uncertain` field, true or false, and the reused hard-case check counts a true value as hard. The page does not say why a case is there. The owner may ask for the clear cases too with `--all`; otherwise Claude's draft stands and is recorded as `decided_by: claude`.
- Answers are saved case by case, so the owner can stop and resume.
- The server listens on this Mac only (`127.0.0.1`) and loads nothing from the internet.

**Consequences.** Agreement between the owner's first answers and Claude's drafts is a blind measure, reported as such. The gold set was not judged this way, and the final report says so.

## ADR-029: A rented large model as a baseline (owner's decision)

**Context.** Owner decisions D-S2-26 and D-S2-27. Five small models scored 0 to 2 of 100 untrained. Nobody can say whether training was needed until a large model has sat the same exam. The comparison is a small language model (SLM) against a large one (LLM).

**Decision.** `python -m lab.rented run --model claude-sonnet-5-6` gives each gold case to Claude Sonnet 5.6 through the Claude Code app on the owner's computer, signed in with the owner's subscription. No access key is used. The prompt is the bake-off's v3 and the cases are gold v2. The slice 1 scorer marks the answers. Results go to `results/rented/{model}/`.
- **A fresh start for every case.** Each case is a new conversation, started in an empty folder, with every tool, memory, project file and setting switched off. The model cannot open the answers or see an earlier case.
- **One try.** An answered case is never asked again. Only a request that brought back no answer is repeated, such as a busy or dropped connection. A run stopped by a usage limit goes on later from the next case. A finished run cannot be replaced.
- **A cut-off or unreadable answer counts as wrong,** as in the bake-off. If the provider refuses a case, the run stops; the owner may then have it counted as unanswered, which also counts as wrong.
- **Account details** are never saved. The app's messages are shown on screen and only a short code is written. An e-mail address inside an answer is blanked before saving.
- `python -m lab.rented try` sends one made-up case, not an exam case, to test the sign-in and the speed. The prompt and settings are not changed after an exam case has been answered.

**Why the model changed before any score.** The first choice was Google's Gemini 3.8 Flash, with Claude left out because Claude drafted the exam. The owner chose not to create an access key and accepted Claude instead (D-S2-27). No exam case had been sent to any large model. The bars below did not change.

**The conflict this brings.** Claude drafted the cases and answers, and decided 54 of the 100 answers; the owner decided 46. A new conversation removes any memory of that work, but not a shared way of judging, so the score may flatter Sonnet. The summary therefore says so and also gives the result for the owner's 46 and Claude's 54 separately. A gap between them is a warning and not a measure of the bias, because the two groups differ in difficulty. This split does not change the verdict.

**What differs from the bake-off, and is stated with the result.**
- The model thinks before it answers. It is asked for its default level, medium. The small models ran with thinking off.
- The app has no temperature setting, so a repeat may give different answers. The small models ran at temperature 0.
- The app sets its own limit on length, far above the 400 tokens of the small models.
- The app adds its own short text to each request, about 430 tokens on the date of the choice: its own instructions, and details of the account and computer. The small models saw the exam prompt only.
- The provider hosts the model and can change it. There is no fingerprint to record, only the name, the app's version and the date.

**The rule, fixed before any score.** Goal G-1's two bars are used: at least 90% right on the cases it answers, and at least 75% of cases answered.
- **Met:** both bars are reached. Renting this model was enough on this exam.
- **Close:** a bar is missed, but the 95% interval of every missed figure still reaches its bar. The exam cannot settle it.
- **Not met:** anything else. This model with this prompt was not enough. It does not show that a stronger model would fail.

**What the result cannot show.** It is one task, on public law, with 100 made-up cases. It is not evidence about a bank's own data or tasks. The gold set is the development exam, so this is a baseline and not the slice's result.

**Could the model have seen the exam?** The provider gives October 2026 as the end of the model's training data. The cases entered this public repository from 2026-11-07, so it should not have.

**Cost.** The run uses the owner's subscription. The record gives what the app reports the same tokens would cost at list price.

**Later.** By the owner's decision, the same model sits the sealed test set once, after the trained model's final scoring (P8-C09), because sending the cases earlier would unseal them. There the owner judges every case before seeing Claude's draft (ADR-028), which is the stronger answer to the conflict above.

## ADR-022: The final report and its verdicts

**Decision.** `python -m lab.final` reads the two final scored folders, `selection.json` and the use record, and computes the paired comparison itself with `lab.stats` (writing `paired.json` unrounded). It writes `results/final/report.md`, which contains:
- **Measures.** The adapter and the untrained model, every slice 1 measure with its Wilson interval, and the paired difference in tier accuracy with its bootstrap interval (EV-7).
- **Verdicts.** `verdict(value, low, target) -> "met" | "met, not proven" | "not met"`, for answered-case accuracy (0.90) and share answered (0.75):
  - met when value ≥ target and low ≥ target;
  - met, not proven when value ≥ target and low < target;
  - otherwise not met.

  The gain is met when the paired interval's low end is above zero, and not met otherwise. Comparisons use unrounded values.
- **Review behaviour** on review and other cases, from the per-case results `evaluate` emits with its one parser. This includes the share of usable hand-offs (a valid review reason and at least one valid article), listing each failure by case ID, and stating how unreadable answers count.
- **Citations.** Citation validity per citation, and the share of answers citing an article that does not exist, with its Wilson interval (R2-ME-5).
- **Development scores.** The chosen copy's gold scores, under a heading that names them development scores. A fallback choice (ADR-019) is stated there.
- **Evidence table.** Every figure with the committed file it comes from, and the adapter fingerprint. The report refuses to write if a figure has no source or a measure has no interval.
- **Re-scores**, if any, with both numbers.
- **Limits:**
  - the near-copy check catches edited copies, not paraphrases;
  - the separation of the sessions that write examples and tests is a procedure, not a mechanism;
  - learning does not flow back through the instruction tokens;
  - scoring is repeatable, but training is not guaranteed bit-identical;
  - a shorter prompt, if one was ever used, is reported against both baselines.

`python -m lab.articles check <record.json>` names every cited article that is not in `articles.json`, or says that all citations are valid (R2-ME-6).

## ADR-025: Extending the end-to-end check to slice 2

**Context.** R2-LG-3. Today `lab/closure.py` reads one guide (a single `GUIDE` constant), has fixed step names, and requires every `lab/*.py` to appear in that guide. It would fail from P5 until P8.
**Decision.**
- **Guides.** `GUIDE` becomes a list, `specs/implementation-guide.md` then `specs-002/implementation-guide.md`. A module passes if it appears in either guide. A slice 2 chunk's learning entry and wiring row are checked only once that chunk has a handover, so the check stays green while slice 2 is built.
- **Slice 2 steps,** each mapped to its wiring rows:
  - `similarity`, `seal` and `examples` on a fixture batch;
  - `trainchild` and `train tracer` on fixture lines (a 20-step run on the Mac);
  - `bakeoff --adapter` in trial mode;
  - `select` on committed fixture metrics;
  - `testset build` and `bakeoff --final` in rehearsal mode (ADR-018), never touching the real use record;
  - `final` on the committed dress-rehearsal metrics.
- **Imports.** The rule "a command imports every module it consumes" is kept, and the wiring rows are written to satisfy it.

## Components

Interfaces are contracts; no bodies.

| Module | Commands and functions | Requirements |
|---|---|---|
| `lab/similarity.py` | `trigram_jaccard(a, b) -> float`, `closest(text, others) -> (id, score)` | R2-TD-8, R2-TD-9, R2-TS-3 |
| `lab/seal.py` | `is_sealed(cases) -> bool`, `use_entries(path)`, `append_use(...)` | R2-TR-8, R2-TS-4 to R2-TS-6 |
| `lab/examples.py` | `check`, `sample`, `spotcheck`, `sectors`, `freeze`; `finance_share(texts) -> float`, `split(examples, seed) -> (train, valid)`, `build_lines(examples, prompt) -> list[dict]` | R2-TD-1 to R2-TD-12 |
| `lab/trainchild.py` | the training child: frozen-prefix loss, per-step JSON callback | R2-TD-7, R2-TR-1 |
| `lab/train.py` | `memory-test`, `tracer`, `run`, `score`; `RunRecord` dataclass per cross-cutting contract | R2-TR-1 to R2-TR-5, R2-TR-7, R2-LG-1, R2-LG-2 |
| `lab/select.py` | `choose(table) -> Choice`; `python -m lab.select` | R2-TR-6 |
| `lab/testset.py` | `check`, `build`, `leakage` | R2-TS-1 to R2-TS-6 |
| `lab/final.py` | `verdict(...)`, `python -m lab.final` | R2-ME-1 to R2-ME-5, R2-ME-7, R2-ME-8 |
| `lab/articles.py` (extended) | `python -m lab.articles check` | R2-ME-6 |
| `lab/prompt.py` (extended) | `render_chat(tokenizer, prompt, template)`, moved from the runner's generator | R2-TD-7 |
| `lab/gold.py` (extended) | the checks and build gain named parameters: id pattern, file stem, spread and quotas | R2-TS-1 |
| `lab/bakeoff.py`, `lab/evaluate.py` (extended) | `--adapter`, `--out`, `--gold`, `--final`, `--trial`; the sealed-file refusal in the shared case loader; per-case results | R2-TR-5, R2-TS-5, R2-TR-8 |
| `lab/closure.py` (extended) | per ADR-025 | R2-LG-3 |

## Integration points

- `records`, `articles` and `stats` are reused unchanged. `bakeoff`, `evaluate`, `prompt` and `gold` gain options or parameters only, and slice 1's tests must still pass.
- `examples` reads the exam prompt by its sha256 pinned in slice 1, so a prompt change is detected.
- `testset` calls slice 1's `gold` checks with test-set parameters, so the two can never drift. A test confirms that the same rules apply to both.

## Error handling and edge cases

- Every refusal names the file, the rule and what would make it pass (slice 1 convention).
- A crashed or killed training child leaves `run.json` with status `crashed` or `stopped-memory`. A record left `running` with no live child is read as `crashed`.
- A copy whose scoring crashes is re-scored. Scoring the gold set is not limited.
- Zero eligible copies is a valid outcome (ADR-019 fallback), not an error.
- A final scoring that crashes leaves a `failed` entry and may be retried once with the same fingerprints.

## Testing strategy

| Component | Test cases |
|---|---|
| `similarity`, `examples` | TC-R2-TD-1-01 to TC-R2-TD-12-02 (fixture batches of a few lines; the 500-count tests use a generated fixture) |
| `trainchild`, `train` | TC-R2-TD-7-01, TC-R2-TD-7-02 (through mlx-lm's own loading); TC-R2-TR-1-01 to TC-R2-TR-4-03, TC-R2-TR-7-01 to TC-R2-TR-7-03, TC-R2-LG-1-01, TC-R2-LG-1-02, TC-R2-LG-2-01 (a stub child that prints JSON lines, plus real memory tests) |
| `bakeoff`, `evaluate`, `seal` | TC-R2-TR-5-01 to TC-R2-TR-5-04, TC-R2-TR-8-01 to TC-R2-TR-8-04; unit tests for the seal by id, by hash, by copy, by rename and through the child-run command |
| `select` | TC-R2-TR-6-01 to TC-R2-TR-6-06; unit tests for the stamp check |
| `testset` | TC-R2-TS-1-01 to TC-R2-TS-6-02 |
| `final`, `articles` | TC-R2-ME-1-01 to TC-R2-ME-8-02 |
| `closure` | TC-R2-LG-3-01, TC-R2-LG-3-02 |
| owner guide | TC-R2-LG-4-01, TC-R2-LG-4-02 |

## Changelog

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-27 | First version | Slice 2 requirements and test cases approved | owner/AI |
| 2026-12-28 | ADR-016: a rejected batch is named after the draw it failed, since a batch can fail twice | P6-C02 build | owner/AI |
| 2026-12-28 | ADR-029: Claude Sonnet 5.6 through the owner's subscription replaces Gemini 3.8 Flash; the owner's and Claude's answers are also reported apart; the bars are unchanged | Owner decision D-S2-27, before any score | owner/AI |
| 2026-12-28 | ADR-029: a rented large model as a baseline, with its rule fixed before any score | Owner decision D-S2-26, R2-ME-9 | owner/AI |
| 2026-12-28 | ADR-016: `check` never edits a batch; surplus lines counted; reasons in order | P6-C01 build and review | owner/AI |
| 2026-12-28 | ADR-027 (runs 1 to 3 as one queue) and ADR-028 (judging page, draft hidden until the owner answers) | Owner decisions D-S2-24 and D-S2-25 | owner/AI |
| 2026-12-28 | Re-check fixes: a killed final scoring counts as failed, with one retry (N3); the re-score command named (N3); rehearsal mode with its own paths (N2) | Design review 002 re-check | owner/AI |
| 2026-12-28 | Seal by content in the shared loader; use record written only by the runner, before and after; one untrained and one adapter scoring per test set; re-score re-evaluates saved outputs; leakage refused per batch; training set locked once test drafting starts; selection guarded by stamped hashes and `selection.json`; runner options `--gold`, `--trial`; adapter fingerprint in compare keys; run counting derived and loopholes closed; `--change` for run 4; memory tests on fixture and frozen lines; tracer command; answer-level invalid-citation share; unrounded `paired.json`; per-case results from evaluate; review records need an article; top-up and spot-check corrections; sector ids listed; new ADR-025 for the end-to-end check; leaf modules `similarity` and `seal`; `status` dropped; ASR reference fixed | Design review 002, themes T3, T4, T6, T8, T9, T11 to T15, T17, T19 | owner/AI |

---

*Developed using the Grounded Vibe Methodology*
