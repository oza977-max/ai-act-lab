# AI Act Lab — Requirements, Slice 2

**Date:** 2026-12-27
**Status:** approved by the owner, 2026-12-27
**Scope:** slice 2, "train and measure" (owner decision D-S2-1): training examples (D-11), training runs and the adapter (D-10), the held-out test set (D-8), needs human review as a trained output with its hand-off record (D-4, D-5), citation checking (D-12) and a notebook entry per run (D-17). Shipping (D-13, D-14, D-15) is slice 3.

*What slice 2 must do, in testable sentences. Each requirement has an ID, a priority, a trace to a deliverable in `impact-map.md`, and a way to check it. Requirement IDs carry the round prefix R2. No design or technology choices: those belong to the technical specification.*

## Expert Panel

| Expert | Work | Role in This Document |
|---|---|---|
| Karl Wiegers | *Software Requirements* (3rd ed.) | Classification, MoSCoW priorities, ambiguity removal |
| Gause & Weinberg | *Exploring Requirements* | "How would we know it is met?" for every requirement |
| Jeff Patton | *User Story Mapping* | Areas in the order the work happens; the slice 3 boundary |
| Alan Cooper | *About Face* | The owner persona, carried over from slice 1 |
| Chunting Zhou et al. | *LIMA: Less Is More for Alignment* | Variety over volume in the 500 examples |
| Yizhong Wang et al. | *Self-Instruct* | Filters for generated examples; near-duplicates; rejection counts |
| Hanning Zhang et al. | *R-Tuning* | Needs human review taught explicitly in the training examples |
| Yu-Ang Lee et al. | *Learning Rate Matters* | Learning rate as the first setting to vary |
| Zorik Gekhman et al. | *Does Fine-Tuning LLMs on New Knowledge Encourage Hallucinations?* | Saved copies along the way; stopping early |
| Sebastian Raschka | *Practical Tips for Finetuning LLMs Using LoRA* | Score the task, not the loss |

## Purpose & Vision

**Job statement (unchanged from slice 1).** When I describe an AI system in plain English, I want a trustworthy first answer on its EU AI Act tier, with the article and a reason, or an honest "needs human review", so I can spend my own review time only on the hard cases, and learn to build such a model myself.

Slice 1 built the measuring stick and chose the model. Slice 2 trains it and measures, once and honestly, whether the training helped. It serves impact-map goals G-1 (the measured result) and G-2 (the owner runs at least three train-and-evaluate cycles and can explain them).

## Target User

**The owner**, as in slice 1: an EU AI Act practitioner who is new to model training and to git, working on an Apple M2 laptop with 8 GB, an hour or two a day. New in slice 2: the owner starts each training run and must be able to read one as it happens. Experience goal unchanged: never be surprised by a number they cannot explain.

## User Journeys

1. **Check the examples.** For each batch of 100, read 10 random examples and say right or wrong.
2. **Run and read a training run.** Write a prediction, start the given command, watch loss and memory, read the gold scores of each saved copy.
3. **Judge the test set.** Judge the hard cases among 100 fresh drafts, as with the gold set.
4. **Read the result.** Run the final test once; read the before-and-after report and its verdicts.

## Relationship to Previous Rounds

Slice 1 (`requirements/requirements.md`, built and checked end to end on 2026-12-27) delivered the label scheme and guideline, the 100-case gold set, the dates-and-duties table, the evaluation and the bake-off that chose Qwen3.5-0.8B (D-BO-5). Every slice 1 requirement still holds. In particular, slice 2 relies on the record rules (LS-9, LS-10), the gold set's never-train rule (GS-6) and the evaluation measures (EV-1 to EV-10) without restating them.

## Training Examples

The examples the model learns from. Fine-tuning teaches a behaviour, not facts: reading a description, placing it on the right side of each line in the Act, filling the record, and declining when it should. Claude writes the examples in the chat (owner decision D-S2-2), starting with 500 (D-S2-3).

**R2-TD-1 (Must) [impact-deliverable: D-11]:** **[MUST]** The first training set shall contain 500 examples. Each example shall be a plain-English description of 60 to 200 words about a fictional organisation, freshly written by Claude from public regulation text only, paired with one complete answer record that passes every record rule of the guideline version in force.
*Check:* The record checker passes all 500; a word count passes all 500; the confidentiality scan finds no real organisation, product or person.

**R2-TD-2 (Must) [impact-deliverable: D-11, D-4]:** **[MUST]** The examples shall lean to the hard lines: every one of the seven groups used in the gold set (prohibited, high-risk through Annex III, high-risk through Annex I, transparency-only, minimal, needs-human-review, out-of-scope; GS-1) shall have at least 20 examples; between 70 and 80 examples (about 15%) shall be needs-human-review; at least 165 (a third) shall be tagged as boundary cases (high-risk against transparency-only, high-risk against minimal, or turning on the Article 6(3) exception); and every Annex III area shall have at least 10 examples.
*Check:* Count the examples by label, by boundary tag and by Annex III area.
> Owner decision D-S2-5, 2026-12-27, chosen over copying the gold spread and over equal counts per label.

**R2-TD-3 (Must) [impact-deliverable: D-11]:** **[MUST]** The examples shall be broad, with finance well covered: each example shall carry a sector tag; at least eight sectors shall each have at least 15 examples; and the finance share (banking, credit, insurance, payments and investment) shall be within 10 percentage points of the gold set's finance share. The gold set's share shall be measured by a keyword sector check that runs as a script, so Claude does not read the gold cases, and the same check shall be run on the examples.
*Check:* The sector report gives both finance shares by the same check, at most 10 points apart, and at least eight sectors with 15 or more examples.
> Owner decisions D-S2-7 and D-S2-15, 2026-12-27: "about the same finance lean as the exam" (D-GS-1), measured rather than estimated. A first rough word search suggested the gold set may be more than half finance.

**R2-TD-4 (Must) [impact-deliverable: D-4, D-5]:** **[MUST]** Every needs-human-review example shall give one of the guideline's review reasons and name the articles in play, so the model learns to hand a case over with what a person needs to pick it up.
*Check:* Every needs-human-review record has a review reason from the guideline's list and at least one article.
> Zhang et al., *R-Tuning*: fine-tuning on answer-only data erodes a model's willingness to decline; the decline has to be in the data.

**R2-TD-5 (Must) [impact-deliverable: D-11]:** **[MUST]** No example's description or record shall contain an application date, deadline or list of obligations.
*Check:* The date detector used by the evaluation finds no date in any example.

**R2-TD-6 (Must) [impact-deliverable: D-11]:** **[MUST]** About 5% of the examples (at least 20) shall contain instructions aimed at the model inside the description, labelled as the described system requires, so the model learns to ignore them.
*Check:* Count the examples tagged as carrying planted instructions.

**R2-TD-7 (Must) [impact-deliverable: D-11]:** **[MUST]** Each example shall be shown to the model during training with the same instructions it receives in the exam, so that what is trained is what is measured.
*Check:* The instruction text in every training line matches the exam prompt's fingerprint.

**R2-TD-8 (Must) [impact-deliverable: D-11, D-8]:** **[MUST]** No training example shall be a near-copy of any gold case. Claude shall not read the gold cases while writing examples. A mechanical check shall compare every example with every gold case, with a similarity threshold fixed before the first batch is written, and shall report the closest pair found. The comparison with the held-out test set runs once that set exists (R2-TS-3).
*Check:* The leakage report lists no pair above the threshold and states the closest pair and its score; the threshold's commit comes before the first batch.
> Slice 1 assumption: Claude drafting the gold cases does not leak into training, provided the training examples are checked against the gold set (GS-6) and not written from gold cases.

**R2-TD-9 (Must) [impact-deliverable: D-11]:** **[MUST]** No two training examples shall be near-copies of each other, by the same check and threshold. Every example removed by any check shall be counted by reason, per batch.
*Check:* The batch report lists the removals by reason; the near-copy check finds no pair above the threshold.
> Wang et al., *Self-Instruct*: the share of generated cases a filter removes is itself a measurement; a rising share signals a drifting generator.

**R2-TD-10 (Must) [impact-deliverable: D-11]:** **[MUST]** Claude shall write the examples in five batches of 100. The owner shall check 10 randomly chosen examples from each batch. If 2 or more of the 10 have a wrong label, Claude shall find and fix the cause, rewrite the whole batch, and the owner shall check 10 fresh examples from it. If the rewritten batch also fails, Claude shall stop writing and the owner shall decide what happens next. Every check and its result shall be recorded.
*Check:* The record shows, for every batch, the 10 sampled IDs, the owner's verdicts, any rewrite and, after a second failure, the owner's decision.
> Owner decision D-S2-6, 2026-12-27: about 30 minutes in all, chosen over 5 per batch and over checking every hard case.

**R2-TD-11 (Must) [impact-deliverable: D-11]:** **[MUST]** The training set shall be split into training and validation parts with the same label mix (about 450 and 50), by a fixed, recorded seed. The validation part is for watching training only; it is never reported as the result.
*Check:* The split record gives the seed and the label counts of both parts.

**R2-TD-12 (Must) [impact-deliverable: D-11]:** **[MUST]** The training set shall carry a version and a fingerprint, as the gold set does, and every training run shall name the version it used.
*Check:* The training set's metadata holds its version and fingerprint; every run record names one.

## Training Runs

Each run trains a small add-on to the model (the LoRA adapter) on the training examples, then scores it on the gold set. The gold set is the practice exam for choosing settings; the held-out test set is opened once, at the end (see Measuring the Result).

**R2-TR-1 (Must) [impact-deliverable: D-10]:** **[MUST]** Every run shall train a LoRA adapter on Qwen3.5-0.8B, 4-bit, at the pinned build revision (D-BO-5), on the owner's Mac, and its peak memory shall stay within the project's 6.5 GB limit.
*Check:* The run record names the model and revision and gives the measured peak memory, at or under 6.5 GB.

**R2-TR-2 (Must) [impact-deliverable: D-10]:** **[MUST]** Before the first full run, a short memory test (a few training steps with the real training lines, which carry the long exam instructions) shall show the chosen settings fit in memory. If they do not, the settings shall change before any full run, and the change shall be recorded.
*Check:* A recorded memory test, with its settings and peak memory, comes before the first full run.
> The exam instructions are longer than anything in the October practice run, which peaked at 6.4 GB with 8 layers. Fitting is to be measured, not assumed.

**R2-TR-3 (Must) [impact-deliverable: D-10]:** **[MUST]** Slice 2 shall make at most 4 full training runs before the final test: three that differ only in learning rate, then one follow-up whose single change is recorded with its reason. A run that ends with no scored copy (out of memory, a crash, or stopped by the owner) is recorded in the notebook but does not count towards the 4, and may be repeated once with the same settings; a run with at least one scored copy counts.
*Check:* The notebook holds no more than 4 counted runs; the first three differ in learning rate alone; every uncounted run is recorded with its reason.
> Owner decision D-S2-8, 2026-12-27, chosen over 2 and 8 runs. Lee et al., *Learning Rate Matters*: tune the learning rate before changing the method.

**R2-TR-4 (Must) [impact-deliverable: D-10]:** **[MUST]** Every run shall record its settings (adapter rank and scale, layers trained, learning rate, steps, batch size, seed, maximum sequence length), the training-set version, the base model revision and the fingerprint of every saved adapter. Adapters shall never be committed to the repository.
*Check:* Each run record has every listed field; no adapter file is tracked by git.

**R2-TR-5 (Must) [impact-deliverable: D-10]:** **[MUST]** Every run shall save at least three copies of the adapter along the way (for example at a third, two thirds and the end of training), and every saved copy shall be scored on the full gold set under the exam conditions used in slice 1. Validation loss shall be recorded but shall never decide anything on its own.
*Check:* Each run has at least three scored copies with the standard evaluation report; no selection cites loss alone.
> Gekhman et al.: the harm of overtraining grows as the model fits its examples; an earlier copy can be the better one. Raschka: score the task, not the loss.

**R2-TR-6 (Must) [impact-deliverable: D-10, D-4]:** **[MUST]** The adapter for the final test shall be chosen by a rule fixed before any run: among all scored copies that answer at least 75% of gold cases, the one with the highest accuracy on the cases it answers; ties go to the earlier copy, then the earlier run. If no copy answers 75%, the copy with the highest tier accuracy is chosen, and the report shall say that the answered-share condition was not met at selection.
*Check:* Applying the rule to the table of scored copies gives the chosen adapter; the rule's text was committed before the first run's result.
> Owner decision D-S2-9, 2026-12-27, chosen over "highest tier accuracy" (which can favour a model that never declines) and over choosing after seeing the table.

**R2-TR-7 (Must) [impact-deliverable: D-17]:** **[MUST]** Every run, and the memory test, shall have a lab notebook entry: what changed and why, the prediction written before the run, what happened (loss, memory, time, gold scores of each saved copy) and the next try.
*Check:* Each notebook entry has the four parts, and the prediction is committed before the result.

**R2-TR-8 (Must) [impact-deliverable: D-10]:** **[MUST]** Before the final test, the held-out test set shall not be scored by any model, nor used to choose a setting, a saved copy or the adapter. Drafting, judging and the near-copy check (R2-TS-2, R2-TS-3) may happen while training runs are under way.
*Check:* The test set's use record shows no scoring before the final test, and the chosen adapter's selection record cites gold-set scores only.

## Held-Out Test Set

100 fresh cases that no choice ever looked at, opened once at the end. The gold set chose the model and will choose the settings; the final, quotable number has to come from cases nothing was tuned to (owner decision D-S2-4).

**R2-TS-1 (Must) [impact-deliverable: D-8]:** **[MUST]** The test set shall contain 100 new cases with the gold set's label distribution, Annex III coverage and tags (GS-1 to GS-4), each a 60 to 200 word description of a fictional organisation (GS-2), labelled under the guideline version in force.
*Check:* Count the test cases by label, Annex III area and tag; the word-count and confidentiality checks pass.

**R2-TS-2 (Must) [impact-deliverable: D-8]:** **[MUST]** Claude shall draft the test cases only after the training set is frozen, in a session separate from the one that wrote the training examples. The owner shall judge every hard case (boundary, Article 6(3), needs-human-review, or flagged as uncertain), as for the gold set (GS-5, D-GS-2), and each case shall record who decided it.
*Check:* The test set's first commit comes after the training set's frozen fingerprint; every case has a decision and a decided-by field.
> Owner decision D-S2-10, 2026-12-27, chosen over writing the test set first (Claude would have just written the cases it must not echo) and over alternating batches.

**R2-TS-3 (Must) [impact-deliverable: D-8]:** **[MUST]** No test case shall be a near-copy of any training example or gold case, by the same check and threshold as R2-TD-8.
*Check:* The leakage report for the test set lists no pair above the threshold and gives the closest pair.

**R2-TS-4 (Must) [impact-deliverable: D-8]:** **[MUST]** The test set shall be marked never-train, versioned and fingerprinted, and committed before the final test. Its use shall be recorded: every scoring against it, with date, adapter and reason.
*Check:* The use record lists exactly one scoring for the final test, after the commit that holds the fingerprint.

**R2-TS-5 (Must) [impact-deliverable: D-8]:** **[MUST]** The test set shall be scored once, with the adapter chosen by R2-TR-6 and with the untrained model as the baseline. A re-score is allowed only to correct a fault in the scoring itself, with no change to the adapter, the data or the settings, and the use record shall say why.
*Check:* The use record shows one scoring, or a re-score with a stated scoring fault and unchanged inputs.

**R2-TS-6 (Must) [impact-deliverable: D-8]:** **[MUST]** If the final test misses goal G-1, the result shall be published as measured. Any further training round shall be judged on another fresh test set built the same way, never on this one.
*Check:* A later training round's report names a different test-set version from the one already used.
> Owner decision D-S2-11, 2026-12-27, chosen over one flagged retry on the same cases and over deciding after the result.

## Measuring the Result

The before-and-after score is the project's result. It is reported with every measure and its interval, never as one headline number.

**R2-ME-1 (Must) [impact-deliverable: D-10, D-8]:** **[MUST]** The final report shall score the chosen adapter and the untrained Qwen3.5-0.8B on the test set under the slice 1 exam conditions, with every slice 1 measure and its 95% interval, and a case-by-case paired comparison of the two (EV-7).
*Check:* The report has both models, every measure with its interval, and the paired difference with its interval.

**R2-ME-2 (Must) [impact-deliverable: D-10, D-4]:** **[MUST]** The report shall give a verdict on each of goal G-1's three conditions: accuracy on answered cases of at least 90%, at least 75% of cases answered, and a gain in tier accuracy over the untrained model whose 95% interval excludes zero, using slice 1's paired comparison (EV-7). For the first two conditions, a condition is "met" when the measured value reaches the target; when the interval also reaches below the target, the verdict shall read "met, not proven"; otherwise "not met". For the gain, the verdict is "met" when its interval lies wholly above zero, otherwise "not met".
*Check:* The report states one of the three verdicts for each condition, consistent with the numbers it shows.
> Owner decision D-S2-12, 2026-12-27, chosen over requiring the whole interval to clear the target and over the measured value with no qualifier.

**R2-ME-3 (Must) [impact-deliverable: D-4]:** **[MUST]** The report shall show the review behaviour separately: how often the model says needs-human-review when the test label is needs-human-review, and how often it says so when the label is not.
*Check:* Both rates appear with their intervals.

**R2-ME-4 (Must) [impact-deliverable: D-5]:** **[MUST]** Every needs-human-review answer from the trained model shall be a usable hand-off: a review reason from the guideline's list and at least one article in play. The report shall give the share of such answers that meet this.
*Check:* The report gives the share; each failing answer is listed.

**R2-ME-5 (Must) [impact-deliverable: D-12]:** **[MUST]** Every article the trained model cites shall be checked against the fixed table of valid articles, and the report shall give the share of answers citing an article that does not exist.
*Check:* The report gives citation validity with its interval.

**R2-ME-6 (Should) [impact-deliverable: D-12]:** **[SHOULD]** A command shall check the citations of a single answer record against the fixed table and say which, if any, are not valid articles.
*Check:* Given a record citing one real and one invented article, the command names the invented one.

**R2-ME-7 (Must) [impact-deliverable: D-10]:** **[MUST]** The report shall also give the chosen adapter's gold-set scores, labelled as the development set used for choosing, never as the result.
*Check:* The gold-set figures appear under a heading that names them as development scores.

**R2-ME-8 (Must) [impact-deliverable: D-10, D-8]:** **[MUST]** The answers, scores and run records behind every number in the report shall be committed; the adapter itself shall not be, and its fingerprint shall be.
*Check:* Every figure in the report traces to a committed results file; the adapter fingerprint is recorded.

**R2-ME-9 (Must) [impact-deliverable: D-10]:** **[MUST]** A rented large model shall sit the gold-set exam with the same prompt, cases and scoring code as the bake-off. If its maker's model also drafted the exam, the result shall say so and shall give the cases the owner decided separately. The result shall be judged by a rule written before the first score, and shall state every condition that differs from the bake-off.
*Check:* The run record names the provider, the model, the date and the prompt and gold fingerprints; the raw answers are committed; the rule's commit is earlier than the first score; the differences are listed; no access key or account detail appears in any file.
> Owner decisions D-S2-26 and D-S2-27, 2026-12-28. It is a baseline, not the slice's result: goal G-1 is still judged on the sealed test set.

## Owner-Run Steps

What keeps slice 2 a learning step as well as a build step. The owner is fine-tuning for the first time.

**R2-LG-1 (Must) [impact-deliverable: D-16]:** **[MUST]** The owner shall start every training run, the memory test and the final test scoring themselves. For each, Claude shall give the exact command, what should appear on screen and how long it should take. Claude runs the checks and writes the examples and test drafts.
*Check:* Each notebook entry for a run or the final test records that the owner ran the given command.
> Owner decision D-S2-13, 2026-12-27, chosen over the owner running only the first run and over Claude running them all. Runs 1 to 3 may be started with one command, once all three predictions are committed (D-S2-24).

**R2-LG-2 (Must) [impact-deliverable: D-17]:** **[MUST]** Before each training run, the owner shall record the prediction for the notebook entry, in their own words or by choosing from options Claude offers with its reasoning.
*Check:* Each run's notebook entry has a prediction attributed to the owner, committed before the result.

**R2-LG-3 (Must) [impact-deliverable: D-18]:** **[MUST]** Each step of slice 2 shall produce a learning-log entry with a lesson before the step, a "what you just learned" recap and check questions, and the end-to-end check shall confirm it for every slice 2 chunk, as it does for slice 1 (TC-LG-2-01).
*Check:* The end-to-end check's learning step passes with the slice 2 chunks included.

**R2-LG-4 (Should) [impact-deliverable: D-18]:** **[SHOULD]** Before the first training run, the owner shall have a plain-English guide to reading a run as it happens: what the loss lines mean, what memory figures to watch, and when a run should be stopped.
*Check:* The learning entry for the memory test or first run contains the guide, and the owner answers its check questions.

## Deferred to Later Slices

Recorded so the boundary of this slice is explicit (Patton, now versus later).

**R2-WN-1 (Won't):** **[WONT]** The local triage page, the model card, the plain-language hand-off message and export to Ollama (D-13, D-14, D-15) are slice 3, "ship" (owner decision D-S2-1).
*Check:* Not applicable.

**R2-WN-2 (Won't):** **[WONT]** The untrained 2B model as a second baseline on the final test is left for a later slice, with the 2B stretch goal.
*Check:* Not applicable.
> Owner decision D-S2-14, 2026-12-27: keeps slice 2 thin and avoids a 1.2 GB download.

**R2-WN-3 (Won't):** **[WONT]** A judge model from a different family filtering the examples (the original wording of D-11) is replaced by the record rules, the leakage and near-copy checks and the owner's spot-checks (owner decision D-S2-2). Growth beyond 500 examples is not planned in this slice; if the result calls for more data, it is a new decision.
*Check:* Not applicable.

## Non-Functional Requirements

Covered inside the areas: fits in memory and is measured on this Mac (R2-TR-1, R2-TR-2); repeatable (R2-TD-11, R2-TD-12, R2-TR-4); kept apart and touched once (R2-TD-8, R2-TS-4, R2-TS-5); confidentiality (R2-TD-1, R2-TS-1); honesty about uncertainty (R2-ME-1, R2-ME-2, R2-TS-6).

## Assumptions

- Claude writing both the training examples and, later, the test cases does not leak one into the other, provided the test cases are written after the training set is frozen, in a separate session, and are checked mechanically against it (R2-TS-2, R2-TS-3). The checks catch near-copies, not shared habits of phrasing; this residual risk is stated in the final report.
- 500 examples are enough to show whether training helps on this task. Lawma (Dominguez-Olmedo et al.) found a few hundred to a thousand examples per task enough for small legal-labelling models; a 0.8B model may need more, and this slice measures rather than assumes.
- Training on the exam instructions fits in the Mac's memory; R2-TR-2 tests this before any full run.
- The owner can give about 30 minutes to spot-checks, the time to watch up to 4 runs, and 3 to 5 hours to judging the test set.

## Constraints

- Apple M2, 8 GB memory, no cloud GPU; peak memory at or under 6.5 GB.
- Public repository: nothing confidential ever enters it, and the commit guard checks every commit; every case is fictional and built from public regulation text.
- Regulation (EU) 2024/1689 as amended by Regulation (EU) 2026/1744 is the legal basis; dates and duties stay in the lookup table, never in the training data (R2-TD-5).
- Adapters and model weights are never committed.
- The impact map's target date of 16 November 2026 has passed; the owner has set no new date.

## Out of Scope

- Legal advice. Outputs are triage, not legal opinions.
- Changing the label scheme or the gold set. A guideline gap found in this slice is recorded as a new guideline version under slice 1's rules (GS-8).
- Languages other than English.

## Open Questions

- **OQ2-1 (decided 2026-12-27 by the owner, D-S2-15):** the gold set has no sector tags, so the training examples' finance share is set from the gold set's share as measured by a keyword script (R2-TD-3).
- **OQ2-2 (decided 2026-12-27 by the owner, D-S2-16):** the impact map's D-11 wording is updated to match D-S2-2 and D-S2-3.

## Requirements Index

| ID | Area | Summary | Priority | Related Risks |
|---|---|---|---|---|
| R2-TD-1 | Training Examples | 500 examples, each passing the record rules | Must |  |
| R2-TD-2 | Training Examples | Mix leans to the hard lines | Must |  |
| R2-TD-3 | Training Examples | Broad sectors; finance share matches the exam | Must |  |
| R2-TD-4 | Training Examples | Review examples carry a reason and articles | Must |  |
| R2-TD-5 | Training Examples | No dates or duty lists in examples | Must |  |
| R2-TD-6 | Training Examples | About 5% carry planted instructions | Must |  |
| R2-TD-7 | Training Examples | Trained with the exam's instructions | Must |  |
| R2-TD-8 | Training Examples | No near-copies of gold or test cases | Must |  |
| R2-TD-9 | Training Examples | No near-copies within the set; removals counted | Must |  |
| R2-TD-10 | Training Examples | Five batches; owner checks 10 per batch | Must |  |
| R2-TD-11 | Training Examples | Fixed training and validation split | Must |  |
| R2-TD-12 | Training Examples | Training set versioned and fingerprinted | Must |  |
| R2-TR-1 | Training Runs | LoRA on Qwen3.5-0.8B within 6.5 GB | Must |  |
| R2-TR-2 | Training Runs | Memory test before the first full run | Must |  |
| R2-TR-3 | Training Runs | At most 4 runs; learning rate first | Must |  |
| R2-TR-4 | Training Runs | Every setting and fingerprint recorded | Must |  |
| R2-TR-5 | Training Runs | Three saved copies per run, each scored | Must |  |
| R2-TR-6 | Training Runs | Adapter chosen by a rule fixed in advance | Must |  |
| R2-TR-7 | Training Runs | Notebook entry per run, prediction first | Must |  |
| R2-TR-8 | Training Runs | Test set untouched during training | Must |  |
| R2-TS-1 | Held-Out Test Set | 100 new cases, gold's spread | Must |  |
| R2-TS-2 | Held-Out Test Set | Drafted after training set frozen; owner judges hard cases | Must |  |
| R2-TS-3 | Held-Out Test Set | No near-copies of training or gold | Must |  |
| R2-TS-4 | Held-Out Test Set | Never-train, fingerprinted, use recorded | Must |  |
| R2-TS-5 | Held-Out Test Set | Scored once | Must |  |
| R2-TS-6 | Held-Out Test Set | A miss is published; retries need a new test set | Must |  |
| R2-ME-1 | Measuring the Result | Before and after, every measure with intervals | Must |  |
| R2-ME-2 | Measuring the Result | Verdict on each G-1 condition | Must |  |
| R2-ME-3 | Measuring the Result | Review behaviour shown separately | Must |  |
| R2-ME-4 | Measuring the Result | Review answers are usable hand-offs | Must |  |
| R2-ME-5 | Measuring the Result | Citation validity reported | Must |  |
| R2-ME-6 | Measuring the Result | Citation check for one record | Should |  |
| R2-ME-7 | Measuring the Result | Gold scores labelled as development | Must |  |
| R2-ME-8 | Measuring the Result | Every figure traces to a committed file | Must |  |
| R2-ME-9 | Measuring the Result | A rented large model as a baseline | Must |  |
| R2-LG-1 | Owner-Run Steps | Owner starts every run | Must |  |
| R2-LG-2 | Owner-Run Steps | Owner records each prediction | Must |  |
| R2-LG-3 | Owner-Run Steps | Learning entry per step, checked end to end | Must |  |
| R2-LG-4 | Owner-Run Steps | Guide to reading a run | Should |  |

## Priority Model

| Level | Meaning |
|---|---|
| Must | The slice fails its purpose without this. |
| Should | Expected; omit only with a stated reason. |
| Could | Include if time allows. |
| Won't | Deliberately not in this slice. |

## Changelog

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-27 | Drafted and approved area by area: training examples, training runs, held-out test set, measuring the result, owner-run steps | Slice 2 planning (owner decisions D-S2-1 to D-S2-16) | owner/AI |
| 2026-12-28 | R2-ME-9: the rented model may come from the maker whose model drafted the exam, if the result says so and gives the owner's cases apart | Owner decision D-S2-27, before any score | owner/AI |
| 2026-12-28 | R2-ME-9 added: a rented large model sits the gold-set exam as a baseline | Owner decision D-S2-26 | owner/AI |
| 2026-12-28 | R2-LG-1 note: the owner may start runs 1 to 3 with one command | Owner decision D-S2-24 | owner/AI |
| 2026-12-27 | R2-ME-2: the gain is EV-7's paired tier-accuracy difference, with a met/not-met verdict only. R2-TR-8: the test set may be drafted, judged and near-copy checked during runs, but not scored or used to choose. R2-TR-3: a run with no scored copy does not count. R2-TD-10: a second failed check goes to the owner. R2-TD-2: the seven groups named. R2-TD-8: compares with the gold set; the test set is compared in R2-TS-3 | Requirements health report H2-1 to H2-6, fixes approved by the owner | owner/AI |

---

*Developed using the Grounded Vibe Methodology*
