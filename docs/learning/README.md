# Learning log

One entry per step of the project, written for the owner, so that by the end this
folder reads as a short textbook on fine-tuning and evaluating a small model. Each
entry has the same shape: the lesson before the step, what we did, the terms that
came up, what you just learned, and a few check questions.

This is separate from `notebook/`, which records individual training runs.

**Catching up?** Start with [the story so far](the-story-so-far.md), a plain-English
recap of the whole project that is updated at every milestone.

| Entry | Step | Date |
|---|---|---|
| [000](000-the-whole-picture.md) | The whole picture, in plain English: read first | 2026-10-27 |
| [001](001-expert-calibration.md) | Choosing the reference shelf: expert calibration (`/gvm-init`) | 2026-10-26 |
| [002](002-finding-the-good-papers.md) | Finding the good papers: an arXiv sweep for small-model fine-tuning | 2026-10-26 |
| [003](003-when-scorers-disagree.md) | When two scorers disagree: approving the expert roster | 2026-10-26 |
| [004](004-impact-map.md) | The impact map: why, who, how, what (`/gvm-impact-map`) | 2026-10-26 |
| [005](005-requirements.md) | Requirements: saying what, testably (`/gvm-requirements`, slice 1) | 2026-10-26 |
| [006](006-test-cases.md) | Test cases: deciding "done" before building (`/gvm-test-cases`, slice 1) | 2026-10-26 |
| [007](007-tech-spec.md) | The technical specification: from what to how (`/gvm-tech-spec`, slice 1) | 2026-10-26 |
| [008](008-design-review.md) | The design review: five narrow readers before building (`/gvm-design-review`) | 2026-10-26 |
| [009](009-first-build-chunk.md) | The first build chunk: red, green, and an honest reviewer (P1-C01) | 2026-10-26 |
| [010](010-first-real-model.md) | A real model on this Mac (P1-C02) | 2026-10-26 |
| [011](011-first-fine-tune.md) | Your first fine-tune (P1-C02b, practice run 001) | 2026-10-27 |
| [012](012-the-words-so-far.md) | The words so far, slowly: every term from the first fine-tune ([film version](012-video.html)) | 2026-10-27 |
| [013](013-record-rules.md) | The rules for a proper answer (P1-C03) | 2026-10-27 |
| [014](014-full-evaluation.md) | The full scoring report: intervals, citations, paired comparison (P1-C04) | 2026-10-27 |
| [015](015-labelling-guideline.md) | The labelling guideline: the rulebook for every gold label (P2-C01) | 2026-10-27 |
| [016](016-the-prompt.md) | The prompt, generated from the guideline (P2-C02) | 2026-10-27 |
| [017](017-dates-table.md) | The dates-and-duties table, checked against the Official Journal (P2-C03) | 2026-10-27 |
| [018](018-gold-tooling.md) | The gold set and its tools, and how you review a batch (P3-C01) | 2026-10-27 |
| [019](019-when-the-guidance-changes.md) | When official guidance changes the rulebook (guideline v2) | 2026-12-21 |
| [020](020-the-exam-is-built.md) | The exam is built: 100 gold cases (P3-C02 to P3-C06, gold batches 1 to 5) | 2026-12-23 |
| [021](021-the-blind-re-check.md) | The blind re-check: is the answer key reliable? (P3-C07, kappa 0.92) | 2026-12-26 |
| [022](022-choosing-the-candidates.md) | Choosing the candidates: checking the model builds (P4-C00) | 2026-12-26 |
| [023](023-the-licence-rules.md) | The licence rules: deciding before the scores (P4-C01) | 2026-12-26 |
| [024](024-the-exam-invigilator.md) | The exam invigilator: the bake-off runner (P4-C02) | 2026-12-26 |
| [025](025-the-bake-off.md) | The bake-off: five models sit the exam (P4-C03) | 2026-12-27 |
| [026](026-choosing-the-base-model.md) | Choosing the base model when nobody passed (P4-C04) | 2026-12-27 |
| [027](027-the-end-to-end-check.md) | The end-to-end check: does the whole thing work from scratch? (P4-C05) | 2026-12-27 |
| [028](028-planning-slice-2.md) | Planning slice 2: what "train and measure" must do | 2026-12-27 |
| [029](029-slice-2-test-cases.md) | Slice 2 test cases: how we will know each promise is kept | 2026-12-27 |
| [030](030-slice-2-build-plan.md) | The slice 2 build plan: how training and measuring will be built | 2026-12-27 |
| [031](031-slice-2-design-review.md) | The slice 2 design review: the plan that would not have fitted | 2026-12-28 |
| [032](032-the-training-step-spike.md) | The spike: proving the training step before building on it | 2026-12-28 |
| [033](033-reading-a-training-run.md) | Reading a training run: loss lines, the memory figures, when to stop (P5-C01) | 2026-12-28 |
| [034](034-doing-the-same-work-once.md) | Doing the same work once: a faster training step, checked to be the same calculation (P5-C02) | 2026-12-28 |
| [035](035-checking-examples-before-they-teach.md) | Checking examples before they teach: near-copies, dates and the exam's secrecy (P6-C01) | 2026-12-28 |
| [036](036-renting-before-training.md) | Renting before training: a rented large model as the baseline, with its rule fixed first (P5-C03) | 2026-12-28 |
| [037](037-ten-out-of-a-hundred.md) | Ten out of a hundred: the owner's spot-check of each batch, and what it can miss (P6-C02) | 2026-12-28 |
| [038](038-when-the-examples-know-the-exam.md) | When the examples know the exam: leakage by meaning, and where to draw the line | 2026-12-29 |
| [039](039-what-six-minutes-of-training-bought.md) | What six minutes of training bought: the early look on 100 and 200 examples (P6-C10) | 2026-12-29 |
| [040](040-reading-the-same-examples-five-times.md) | Reading the same examples five times: the third early look (P6-C11) | 2026-12-29 |
