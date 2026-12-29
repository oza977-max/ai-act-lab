# AI Act Lab

A learning project, built in public: fine-tune a small open language model, on a
laptop, to triage AI systems under the EU AI Act. Everything here, including the
mistakes, is written so that someone else can learn from it.

You describe an AI system in plain English. The model returns a structured record:
risk tier, the Annex III category if high-risk, the article it relied on, a
one-sentence reason, or an honest "needs human review". A small, maintained lookup
table, not the model, attaches the current dates and duties for that tier.

**Honesty:** a 0.8B-parameter model is not a lawyer. The target is a triage assistant
that is right about nine times in ten on the cases it answers, hands the rest to a
human, and runs with no data leaving the laptop. This is a learning project, not
legal advice.

**Status (2026-12-29):** **the first real training is done.** Trained on the laptop for
[about 6 minutes](docs/learning/039-what-six-minutes-of-training-bought.md) on 100 of its own
examples, the small model went from 0 to **46 of 100** on the exam. Trained on 200, it scored
**45**: no clear gain, so more examples alone did not help at this amount of training. The owner had
predicted 90 and 95. Reading the 200 examples five times instead of two gave
[**53**](docs/learning/040-reading-the-same-examples-five-times.md), inside the owner's prediction of 45
to 55, but still below the bar for claiming a real gain. The model learned the answer format but not yet the distinctions between tiers,
and on 200 examples 17 answers got stuck repeating a phrase. For comparison, a rented large model
scored 97. The full plan (500 examples, four runs, a sealed test) continues. Earlier: slice 1 complete: base model chosen (Qwen3.5-0.8B) and the whole pipeline checked end to end. Slice 2 (train and measure) is planned: its [requirements](requirements/requirements-002.md), [112 test cases](test-cases/test-cases-002.md) and [build plan](specs-002/implementation-guide.md) are approved, and its [design review](design-review/design-review-002.html) found and fixed a plan that would not have fitted in memory. The build has started: a first [spike](notebook/2026-12-28-01.md) proved the new training step works (its learning signal matches an independent calculation to 4 parts in a million) and measured it: 6 trained layers fit at 5.3 GB, about 5.8 seconds a step; 8 do not. The
training tools are now built and tested: a [memory test and a practice "tracer" run](build/handovers/P5-C01.md)
that trains, saves copies and scores a copy with the real exam, with a guard that stops
training above 6.5 GB. The owner then ran the memory test (6 layers fit: peak 4.78 GB) and a
20-step practice run. Its copy learned the answer format but gave the same answer to
every trial case, so its score is marked "trial, not evidence": a practice run proves the
pipe works, not that the model learned. The training step was then made
[about twice as fast](docs/learning/034-doing-the-same-work-once.md) (2.5 seconds, from 5.4):
the same calculation, checked in high precision; in training the results differ only by rounding. A
[checker for the training examples](docs/learning/035-checking-examples-before-they-teach.md) is
built too: it removes bad answers, dates and near-copies, with the copy limit fixed before the
first example was written. To find out whether training is needed at all, a
[rented large model](docs/learning/036-renting-before-training.md), Claude Sonnet 5.6, sat the same
exam: a small model against a large one, with the pass mark fixed first. It
[met both bars](results/rented/claude-sonnet-5-6/summary.md): 88 right of the 90 cases it answered.
So on this exam accuracy alone does not justify training. What a small model could still offer is
running on your own computer, with no data leaving it. Claude also drafted this exam, so read the
result with care: on the 46 answers the owner decided, Sonnet got 35 right of the 36 it answered. The
[spot-check tool](docs/learning/037-ten-out-of-a-hundred.md) is built as well: the owner judges ten
examples drawn at random from each batch of 100, and two wrong means the batch is rewritten. The
evaluation tool works and now marks answers strictly (a wrong field, a missing box
or a second sentence makes an answer count as wrong, and any date in an answer is
flagged), a first model runs on the laptop, and the owner has run a first practice
fine-tune. The evaluation report is complete: every number carries a 95% interval,
cited articles are checked against the official text (including the July 2026
amendment), and two models can be compared case by case. Phase 2 has started:
the [labelling guideline](docs/guideline/labelling-guideline.md), the rulebook for
every gold label, is drafted with 18 worked examples and four owner decisions,
and the owner approved it. The [zero-shot prompt](prompts/zero-shot-v3.txt) is now
generated from that guideline, so the two cannot drift apart. The
[dates-and-duties table](data/dates/dates-table.toml) is built, every date read
from the Official Journal, and the owner approved it. Phase 2 is complete.
Phase 3's exam is built: 100 gold cases, judged and fingerprinted, leaning towards
finance, the owner's field. In the current exam (v2) the owner judged 46 cases, including all 33 hard ones;
Claude accepted 54 clear-cut ones, and every case records who decided it. In December the Commission's final guidance on
Article 50 changed how AI-written summaries are treated, so the rulebook and the
prompt moved to version 2 and every exam case was re-checked under it. A blind re-check of 20 cases,
three days later, gave the same answer on 19 (kappa 0.92, 95% interval 0.74 to 1.00, target 0.8).
The one difference became a new rule (rulebook v3) and exam v2. Phase 3 is complete.
Phase 4, the bake-off of five candidate models, has started: the candidates are checked,
the licence rules approved before any score, the exam runner built, and the owner has run
all five on the full exam. Untrained, none can do it reliably yet: at most 16 of 100 answers
were valid records, and the best tier score was 2 of 100. The comparison is published and the owner chose Qwen3.5-0.8B as the base model. An
[end-to-end check](results/end-to-end/report.md) then ran every tool again from a fresh copy
of the repository: all 19 steps passed, and the chosen model gave the same 100 answers, word
for word, as in the bake-off. Phase 4 and slice 1 are complete. Slice 2, the real fine-tune, is planned: 500 training
examples, at most 4 training runs, and 100 fresh test cases used once, with every rule for
choosing and judging fixed before any result. The first target date (16 November
2026) was missed; the owner chose to keep going at a sustainable pace instead of
setting a new one.

## Start here

Pick the path that fits you:

- **Catching up, or new here.** Read [the story so far](docs/learning/the-story-so-far.md):
  the whole project in plain English, kept up to date.

- **Curious, no technical background.** Read
  [the whole picture](docs/learning/000-the-whole-picture.md) (a six-step story about
  training a junior colleague), then watch [the seven-minute film](docs/learning/012-video.html).
- **You want to learn to fine-tune a small model.** Follow the
  [learning log](docs/learning/README.md) in order. Each entry is one step, with a
  lesson, what happened, the new words and check questions. The
  [glossary](docs/01-glossary.md) covers every term.
- **You want to see how an AI assistant can build software you can trust.** Read
  [how this was built](docs/how-this-was-built.md), then open any file in
  [build/handovers](build/handovers/) to see one chunk's full record.
- **You want to run it.** Jump to [Run it yourself](#run-it-yourself).

<!-- stats:start -->
## Progress at a glance

*Counted from the repository by `scripts/repo_stats.py` on 2026-12-29; nothing in this block is typed by hand.*

| Measure | Now |
|---|---|
| Build chunks done | 27 of 51 (5 of 8 phases complete) |
| Automated tests | not measured (skipped) |
| Independent review passes | 80 passes over 27 chunks; 150 serious findings caught and fixed before commit |
| Learning entries | 41, plus 1 film |
| Training runs logged | 7 |
| Commits | 139 |

**Build log.** Each chunk is reviewed by an independent reviewer until a pass finds nothing serious; the numbers show the serious findings each pass found.

| Chunk | What it builds | Review passes | Record |
|---|---|---|---|
| P1-C01 | Skeleton, guard hook, first evaluation | 4 → 2 → 0 | [handover](build/handovers/P1-C01.md) |
| P1-C02 | Model smoke test (tracer) | 2 → 0 | [handover](build/handovers/P1-C02.md) |
| P1-C02b | Practice fine-tune (owner-run) | 0 | [handover](build/handovers/P1-C02b.md) |
| P1-C03 | Record rules | 0 → 0 | [handover](build/handovers/P1-C03.md) |
| P1-C04 | Full evaluation | 1 → 0 | [handover](build/handovers/P1-C04.md) |
| P2-C01 | Guideline v1 | 10 → 8 → 3 → 4 → 3 → 1 → 0 | [handover](build/handovers/P2-C01.md) |
| P2-C02 | Prompt build | 1 → 1 → 0 | [handover](build/handovers/P2-C02.md) |
| P2-C03 | Dates table | 6 → 3 → 0 | [handover](build/handovers/P2-C03.md) |
| P3-C01 | Gold tooling | 5 → 1 → 0 | [handover](build/handovers/P3-C01.md) |
| P3-C02 | Gold batch 1 | 2 → 0 | [handover](build/handovers/P3-C02.md) |
| P3-C03 | Gold batch 2 | not recorded | [handover](build/handovers/P3-C03.md) |
| P3-C04 | Gold batch 3 | not recorded | [handover](build/handovers/P3-C04.md) |
| P3-C05 | Gold batch 4 | not recorded | [handover](build/handovers/P3-C05.md) |
| P3-C06 | Gold batch 5 | 6 → 2 → 1 → 4 → 0 | [handover](build/handovers/P3-C06.md) |
| P3-C07 | Blind re-label | 4 → 2 → 0 | [handover](build/handovers/P3-C07.md) |
| P4-C00 | Spike: candidate builds | 4 → 1 → 0 | [handover](build/handovers/P4-C00.md) |
| P4-C01 | Licence criteria | 7 → 4 → 1 → 0 | [handover](build/handovers/P4-C01.md) |
| P4-C02 | Bake-off runner | 7 → 1 → 0 → 0 → 1 → 0 | [handover](build/handovers/P4-C02.md) |
| P4-C03 | Owner runs the bake-off | 6 → 2 → 1 → 0 | [handover](build/handovers/P4-C03.md) |
| P4-C04 | Comparison and choice | 7 → 4 → 0 → 3 → 1 → 0 | [handover](build/handovers/P4-C04.md) |
| P4-C05 | End-to-end closure | 7 → 2 → 1 → 0 | [handover](build/handovers/P4-C05.md) |
| P5-C01 | Spike and tracer: our training step, memory guard, train, save, score | 4 → 1 → 0 | [handover](build/handovers/P5-C01.md) |
| P5-C02 | Reuse the frozen layers' work | 0 → 1 → 0 | [handover](build/handovers/P5-C02.md) |
| P5-C03 | Rented large-model baseline | 1 → 1 → 1 → 0 | [handover](build/handovers/P5-C03-v2.md) |
| P6-C01 | Example checks and near-copy filter | 1 → 1 → 0 | [handover](build/handovers/P6-C01.md) |
| P6-C02 | Spot-check flow | 2 → 0 | [handover](build/handovers/P6-C02.md) |
| P6-C03 | Mix, sector and freeze tooling | not started |  |
| P6-C04 | Batches 1 to 5 (P6-C08 ends with the freeze) | not started |  |
| P6-C05 | Batches 1 to 5 (P6-C08 ends with the freeze) | not started |  |
| P6-C06 | Batches 1 to 5 (P6-C08 ends with the freeze) | not started |  |
| P6-C07 | Batches 1 to 5 (P6-C08 ends with the freeze) | not started |  |
| P6-C08 | Batches 1 to 5 (P6-C08 ends with the freeze) | not started |  |
| P6-C09 | Memory test on the real lines (owner) | not started |  |
| P6-C10 | Early look: train on 100 and on 200 (D-S2-28) | 1 → 0 | [handover](build/handovers/P6-C10.md) |
| P7-C01 | Run machinery | not started |  |
| P7-C02 | Selection rule | not started |  |
| P7-C03 | Runs 1 to 3 (owner) | not started |  |
| P7-C04 | Runs 1 to 3 (owner) | not started |  |
| P7-C05 | Runs 1 to 3 (owner) | not started |  |
| P7-C06 | Run 4 (owner, one change) | not started |  |
| P7-C07 | Choose the adapter | not started |  |
| P8-C01 | Test-set tooling and sealing | not started |  |
| P8-C02 | Test batches 1 to 5 (owner judges) | not started |  |
| P8-C03 | Test batches 1 to 5 (owner judges) | not started |  |
| P8-C04 | Test batches 1 to 5 (owner judges) | not started |  |
| P8-C05 | Test batches 1 to 5 (owner judges) | not started |  |
| P8-C06 | Test batches 1 to 5 (owner judges) | not started |  |
| P8-C07 | Build and seal the test set | not started |  |
| P8-C08 | Final-report tooling and dress rehearsal | not started |  |
| P8-C09 | Owner runs the final test | not started |  |
| P8-C10 | End-to-end closure, slices 1 and 2 | not started |  |
<!-- stats:end -->

---

## How we approached it

### 1. Start from one design decision

The EU AI Act's dates changed in July 2026 (Regulation (EU) 2026/1744, the Digital
Omnibus on AI) and will change again. A model trained on dates would recite stale
ones with full confidence. So **the model learns judgement and output format; dates
and duties live in a maintained lookup table with sources and "last checked"
dates.** Published evidence supports this: fine-tuning a model on facts it does not
already know makes it hallucinate more (Gekhman et al., EMNLP 2024).

### 2. Use a method that forces evidence before code

The project follows the Grounded Vibe Methodology: one phase at a time, each
reviewed by the owner before the next, every decision tied to a named published
source. [How this was built](docs/how-this-was-built.md) explains the method for
newcomers. The phases so far, each with its artefact:

| Phase | What it produced | Read |
|---|---|---|
| Expert calibration | The reference shelf: 22 authorities, each scored twice independently | `init/init-001.md`, `scoring-reports/` |
| Reading list | 60 arXiv papers on small-model fine-tuning, each checked at source | `docs/02-reading-list-slm-fine-tuning.md` |
| Impact map | Two measured goals, three people, eighteen deliverables | `impact-map.md` |
| Requirements | 45 testable requirements for the first slice | `requirements/requirements.md` |
| Test cases | 64 tests written before any code | `test-cases/test-cases.md` |
| Technical spec | Four short specs and a build guide of small chunks | `specs/` |
| Design review | Five independent reviewers; 59 findings, all fixed | `design-review/design-review-001.html` |
| Build | Test-first code, each chunk reviewed until clean | `build/handovers/` |

### 3. Measure before training

The goals are numbers, not adjectives: on a held-out test, at least 90% right on the
cases the model answers, at least 75% of cases answered, and a gain over the
untrained model larger than its margin of error. "Needs human review" is a designed
output, scored with two numbers together (accuracy when answering, and share
answered), because accuracy alone can be bought by refusing everything (Geifman and
El-Yaniv, NeurIPS 2017). Every number carries a 95% interval (Miller, 2024).

The measuring stick is built first: a labelling guideline, 100 "gold" cases (46
judged by the owner, including every hard case; 54 clear-cut ones accepted by
Claude, in exam v2), and an evaluation tool proven on a ten-case set small enough to count by hand.

**Who decides the gold labels.** Claude drafts every case with a proposed answer.
The owner judges every hard case: boundary cases, cases that turn on the
Article 6(3) exception, and every "needs human review" case. After reviewing the
first 17 cases and agreeing with all of them, the owner asked Claude to accept its
own clear-cut drafts, to save time (decision D-GS-2, 2026-11-07). Every gold case
records who decided it (`decided_by`), and the build reports the split, so readers
can judge how much of the exam rests on a person's judgement. An exam partly
labelled by the author of its drafts is weaker evidence than one judged entirely
by a person; the blind re-label check (20 random cases, answered blind by the owner)
measured how much that matters: 12 of the 20 had been decided by Claude, not judged by the owner; the owner's blind answer matched on all 12, and on 7 of the 8 they had judged before.

### 4. Compare base models instead of assuming one

Five candidates under 2B parameters are measured on the same cases before choosing:
Qwen3.5-0.8B, Llama 3.2 1B, Gemma 3 1B, EuroLLM-1.7B (EU-funded, Apache 2.0; its 2512
release, shrunk to 4 bits on this Mac) and MiniCPM5-1B (added in December as the one newer
model that met the same rules).
Licence and provenance criteria for a European compliance audience were written down
and approved before any bake-off score existed
([licence criteria](docs/bakeoff/licence-criteria.md)): MiniCPM5-1B and EuroLLM are
acceptable; Qwen, Llama and Gemma are acceptable with conditions; none is excluded.
Qwen3.5-0.8B had been scored once before, in the October practice run on public data;
the criteria disclose it.

### 5. Get hands-on early

A practice fine-tune on public data (the CC-BY-4.0 AI Act Evaluation Benchmark,
Davvetas et al., 2026) comes before the gold set, so the owner learns the training
loop in the first week. It is labelled practice: its numbers decide nothing.

## What we measured so far

| On an Apple M2 with 8 GB | Result |
|---|---|
| Qwen3.5-0.8B, 4-bit: download | 652 MB |
| Loading, including safety checks | about 2.5 s |
| One answer | about 1.6 s |
| Peak memory while answering | 0.67 GB |
| Untrained answer to a simple case | Wrong tier, garbled fields (the starting point) |

**Practice fine-tune** (public benchmark data; 20 held-out cases, far too few to be a
measurement):

| | Result |
|---|---|
| Training memory | Batch size 4 ran out of memory; batch 1 with gradient checkpointing and 8 layers peaked at 6.4 GB |
| Memory test 01 (owner-run): 10 steps, 6 layers, practice lines | passed: peak 4.78 GB against the 6.5 GB limit, about 5.4 s a step ([notebook](notebook/2026-12-28-02.md)) |
| Practice run (owner-run): 20 steps | 2.1 minutes, peak 4.97 GB; its copy gave readable records on 5 of 5 trial cases but the same answer to all 5, so its 3 of 5 "correct" is luck, not evidence |
| Same 20 steps after the speed-up (run by Claude) | 0.97 minutes, about 2.5 s a step, peak 4.78 GB; losses within 0.02 of the owner's run ([notebook](notebook/2026-12-28-03.md)) |
| Training time | 12 minutes for 300 steps; trainable share 0.24%; adapter 7.2 MB |
| Validation loss | 1.003 at the start, 0.149 at the end, still falling |
| Held-out label accuracy | 5 of 20 untrained (it said "high-risk" every time); 16 of 20 after training |
| Halfway snapshot (step 200) | Good loss (0.176) but 0 usable answers: every answer looped repeating article numbers |

**Early look: the first real training** (2026-12-29, decision D-S2-28; same settings for both:
two passes, rate 1e-4, 6 of 24 layers, seed 2612; scored on the 100-case exam;
[100 report](results/early-look/100/report.md), [200 report](results/early-look/200/report.md), [5-pass report](results/early-look/200-p5/report.md)):

| | Untrained | 100 examples | 200 examples | 200 examples, 5 passes | Rented large model |
|---|---|---|---|---|---|
| Tier correct (95% interval) | 0 of 100 | **46** (37% to 56%) | **45** (36% to 55%) | **53** (43% to 62%) | 97 (92% to 99%) |
| On the 47 cases with no similar training example | — | 22 | 21 | 26 | — |
| Readable answers | 1 | 98 | 83 | 97 | 100 |
| Training time on the laptop | — | 5.9 minutes | 11.6 minutes | 29.0 minutes | none |
| Peak memory (limit 6.5 GB) | — | 3.8 GB | 3.7 GB | 3.9 GB | — |
| Owner's prediction | — | 90 | 95 | 45 to 55 | — |

What it learned: the format (valid records, real articles, no dates). What it did not: in neither
look did it get a single prohibited or needs-human-review case right, and it never sent a case to
human review, though 10 needed it. With 100 examples it also put 13 of the 35 high-risk cases in the
lighter transparency-only tier. A yardstick: answering "high-risk" every time would score 35, since 35
of the 100 cases are high-risk, so 46 is a modest step past that. With 200 examples it began to answer
"minimal" and was right more often when readable (54%, from 47%), but 17 answers looped until cut
off, which cancelled the gain. Five passes (decision D-S2-30) cut the loops to 3 and the model began
to send cases to human review, but it still got no prohibited case right and now calls most minimal
cases high-risk. Its training loss fell to 0.06: it nearly knows its examples by heart, so more passes
alone are near their limit. The "similar training example" list is in
[exam-neighbours.json](data/train/batches/exam-neighbours.json); it was judged by agents, not a person.

**Bake-off candidates, load test** (one sample case each, untrained, 2026-12-26; one
case says nothing about accuracy):

| Candidate | Weights on disk | Load | One answer | Peak memory | Answer readable as a record |
|---|---|---|---|---|---|
| Qwen3.5-0.8B | 625 MB | 2.2 s | 1.6 s | 0.67 GB | no |
| Llama 3.2 1B | 695 MB | 2.1 s | 3.9 s (ran to the 400-token limit) | 0.88 GB | no |
| Gemma 3 1B | 733 MB | 2.6 s | 1.7 s | 0.90 GB | no |
| MiniCPM5-1B | 608 MB | 1.6 s | 1.1 s | 0.87 GB | no |
| EuroLLM-1.7B (2512, shrunk here) | 932 MB | 2.1 s | 2.7 s | 1.19 GB | no |

**Bake-off runner, three-case trials** (the real prompt and exam, untrained, 2026-12-26;
three cases say nothing about accuracy, only time and memory):

| Candidate | Seconds per case | Peak memory |
|---|---|---|
| Qwen3.5-0.8B | 6.7 | 1.71 GB |
| Llama 3.2 1B | 9.3 | 1.50 GB |
| Gemma 3 1B | 6.1 | 1.50 GB |
| MiniCPM5-1B | 6.3 | 1.36 GB |
| EuroLLM-1.7B | 18.5 | 2.08 GB |

**Small against large, same exam** (100 gold cases, nobody trained; Sonnet run once on 2026-12-28;
[full summary](results/rented/claude-sonnet-5-6/summary.md)):

| | Qwen3.5-0.8B (small, on the laptop) | Claude Sonnet 5.6 (large, rented) |
|---|---|---|
| Tier correct | 0 of 100 | 97 of 100 (95% interval 92% to 99%) |
| Valid records | 1 of 100 | 100 of 100 |
| Cases answered (bar 75%) | 1 of 100 | 90 of 100 (83% to 94%) |
| Right when it answered (bar 90%) | 0 of 1 | 88 of 90 (92% to 99%) |

The conditions were not identical: Sonnet thinks before it answers and has more room to write. Claude
drafted the exam and Sonnet is a Claude model, so the two may share a way of judging. The final test,
where the owner judges every case before seeing Claude's draft, is the stronger check.

**Bake-off, full exam** (100 gold cases, zero-shot, untrained, run by the owner on
2026-12-27; [results](results/bakeoff/)):

| Candidate | Tier correct (95% interval) | Readable records | Seconds per case | Peak memory |
|---|---|---|---|---|
| Qwen3.5-0.8B | 0 of 100 (0% to 4%) | 1 | 5.7 | 1.71 GB |
| Llama 3.2 1B | 0 of 100 (0% to 4%) | 0 | 8.8 | 1.50 GB |
| Gemma 3 1B | 2 of 100 (1% to 7%) | 16 | 7.0 | 1.50 GB |
| MiniCPM5-1B | 0 of 100 (0% to 4%) | 0 | 6.0 | 1.36 GB |
| EuroLLM-1.7B | 0 of 100 (0% to 4%) | 0 | 13.8 | 2.08 GB |

None was excluded. "Readable" means a valid record that passes all the record rules. All 16
of Gemma's repeat the prompt's worked example (12 exactly, 4 with a few words of the reason
changed), so its 2 correct tiers come from copying. Qwen writes a full record almost every
time, but its fields contradict each other. A repeat run
of Gemma gave 100 of 100 identical answers.

**Base model chosen: Qwen3.5-0.8B** (the owner, 2026-12-27, decision D-BO-5). Score could
not decide it, since nobody passed. The recommendation the owner chose from leads with two
reasons: it is the only candidate shown to train on this 8 GB Mac (a short memory test
peaked at 6.4 GB), and it already writes the record's shape. The trade-off is its
undisclosed training data; the fallbacks are MiniCPM5-1B, which publishes its data, and the
2B stretch model. See
the [comparison](results/bakeoff/comparison.md), rebuilt from every saved answer, and the
[recommendation](results/bakeoff/recommendation.md), committed before the choice.

**Answer-key check** (the owner answered 20 random exam cases blind, three days
after building the exam, and only the tier was compared; [result](data/gold/relabel/score.json)):

| | Result |
|---|---|
| Same answer | 19 of 20: 12 of 12 on cases Claude had decided, 7 of 8 on cases the owner had judged |
| Cohen's kappa | 0.92 (95% interval 0.74 to 1.00); target 0.8, met but not proven. Agreement shows consistency, not that the answers are legally right |
| The one difference | Tenant screening from credit reports; settled as high-risk, which became rulebook v3 and exam v2 |

## What went wrong, and how it was caught

Kept here on purpose: these are the most useful lessons.

- **The owner's prediction missed by about half, and that is kept.** The owner predicted 90 and 95;
  the scores were 46 and 45. The predictions were written down before training, so the miss is
  visible rather than explained away. The lesson so far: a model can learn the shape of an answer
  long before it learns the judgement inside it, and a lower training loss (0.33 against 0.41) did
  not mean a better score.
- **A check's raw list must be committed when it is made.** To score the "clean" exam cases, the
  pair list from the earlier meaning check was needed, but only its summary had been committed.
  It had to be recovered from the session record. It is now in the repository.
- **A reviewer can be wrong, and so can we.** A paper's figure in the reading list
  ("tens to a few hundred examples per task") came from an older version; checking
  the source before citing it found "a few hundred to a thousand". A verification
  pass also recorded a dataset as unlicensed; a direct check found CC-BY-4.0. Both
  are corrected, with changelog rows.
- **Specs that read well can still be unbuildable.** The design review found that
  "fits in 8 GB" had no actual limit and that the review spreadsheet could not hold
  every field. Both would have broken the build.
- **A failed test is a question, not a verdict.** The spike's first gradient test
  missed its threshold by a few per cent. Rather than loosen the threshold, one thing
  was changed: the number precision. In 32-bit the two calculations agreed to 4 parts in
  a million, so the gap was rounding, not a bug. The same spike found mlx holding 3 to 5 GB
  of freed memory that the Mac still counted; capping it is now part of the design.
- **A safety guard that looks once a second can blink.** The first real practice run
  showed mlx's own memory peak (3.95 GB) above anything the guard had seen reading
  memory once a second (3.49 GB). The guard now reads four times a second and also
  stops on mlx's own figure; read that way, the same run peaked at 4.35 GB.
- **A safety check you must remember to run is not a check.** The confidentiality
  guard started as a word list run by hand; reviews found that file names with
  spaces and lines starting "++" slipped past it. It is now a git pre-commit hook
  with a private, never-committed name list, and tested.
- **Download listings need checking.** The first model is a vision-and-text model
  converted with a different tool, and its listing named a base model. Both were
  checked before downloading; every weights file is now fingerprint-verified.
- **Loss is not the result.** Halfway through practice training, the validation loss
  looked good while every answer was stuck in a loop. Only reading real answers
  showed it. Messy article lists in the practice data had taught the habit.
- **Borrowed memory estimates.** A figure from another project (3.9 GB to train a 0.8B
  model) did not hold here; a two-step test run found the real limits before the
  owner's run.
- **Detectors make two kinds of mistake.** The first date detector missed
  "2 august 2026" (lowercase) and wrongly flagged "Section 6.5.2026"; the
  one-sentence check rejected "Example Ltd. screens CVs." because of the period in
  "Ltd.". An independent reviewer found all three by throwing about 60 odd inputs
  at the code; each now has a test.
- **The law's structure is not uniform.** The first valid-article table, read from
  the Official Journal, gave Article 3 no entries because it has numbered
  definitions rather than paragraphs. A model citing "Art. 3(1)" (the definition of
  an AI system) would have been marked as inventing law. A reviewer caught it.
- **A rulebook's examples can break its own rules.** The labelling guideline passed
  its own tests at once, because the tests checked shape, not consistency.
  Independent reviewers needed seven rounds (10, 8, 3, 4, 3, 1 and 0 serious
  findings) to make every rule precise enough that two careful readers would
  agree. Along the way they showed that the first draft had missed two new bans
  in the 2026 amendment, and that two "unsettled law" examples were in fact
  decidable. Two findings were judgement calls and went to the owner.
- **One case is a smoke test, not a result.** The untrained model read the new
  4,400-token prompt in about five seconds, then wrote `"null"` as text and
  looped on article numbers. After one added line it stopped looping but copied
  the prompt's example record instead. We stopped tuning there: fitting the prompt
  to one case is the same trap as fitting a model to its training data.
- **A list that looks complete misleads as much as a wrong date.** No date in the
  dates table was ever wrong, but the first draft listed only some of the
  high-risk duties without saying so. Reviewers needed three rounds (6, 3 and 0
  serious findings); every high-risk entry now says what it leaves out.
- **The worst bug is silent.** The first version of the gold tools would have
  ignored a label the owner typed if they forgot to switch "accept" to "change".
  Reviewers (5, 1 and 0 serious findings) also showed how ordinary spreadsheet
  habits could lock the owner out. Now every surprise is reported by case id,
  and nothing Claude drafts reaches the owner unless it reads back unchanged.
- **A provisional rule earned its label.** The first rulebook read AI-written
  summaries as exempt from Article 50 marking, and said that reading was
  provisional. The Commission's final guidance (November 2026) said otherwise.
  Because the rule was marked, the fix was quick: rulebook v2 and prompt v2; two
  cases gained the transparency flag and two others gained a cited article, and every
  case was re-stamped so no answers mix versions.
- **"Fictional" names were sometimes real.** An independent legal review of all
  100 cases found no wrong tier or route (one case, reworded for clarity, moved to a
  different Annex III point within the same area), but several invented company names belonged to
  real organisations (one, a US bank, appeared in 14 cases). Every
  organisation and place name was replaced with a coined word and web-checked.
  The old names remain visible in this repository's history; the owner chose to
  fix forward and say so here rather than rewrite history. None was the owner's
  workplace.
- **An answer key nobody disagreed with.** The owner changed none of the 45
  drafted answers they judged (Claude accepted the other 55). That may mean good drafts, or that agreeing was too easy; the blind
  re-check of 20 cases was there to tell the two apart. Three days later the owner
  gave the same answer on 19 of 20 (kappa 0.92; with 20 cases the 95% interval is
  0.74 to 1.00, so the target of 0.8 is met but not proven).
- **A "blind" check that wasn't.** The first re-check sheet listed cases by exam
  number, and every batch of 20 runs in the same order of answers, so the order
  hinted at the answers. The independent review caught it before any answer was
  given; the sheet now shuffles the cases under neutral names. Five descriptions had
  been shown once in the old order.
- **Renting and credit.** The one re-check difference was a tenant-screening tool
  using credit reports: needs-human-review the first time, high-risk the second.
  The owner settled it as high-risk (recital 58 names housing as an essential
  service decided by credit scoring; the definition used builds on the Commission's
  draft Article 6 guidelines, which are provisional), which became rulebook v3. To keep the agreed
  mix of answers, one plain credit case was retired and a new hard case added:
  exam v2, with v1 kept unchanged.
- **Same exam, different prompt.** Llama 3.2's chat template writes today's date into
  the prompt, so a re-run on another day would have sent Llama a different exam. The
  independent review caught it before any bake-off run; the date is now fixed, with a
  test that no model's prompt contains today's date.
- **A packaging fault that looked like a model fault.** The 4-bit Gemma copy forgot to
  list Gemma's end-of-turn signal, so Gemma kept talking until the limit. The registry
  now adds the signal, so Gemma is not scored down for someone else's mistake.
- **One rare character could have excluded a model.** Answers can contain unusual
  Unicode line breaks; the first runner split its answers file on them and would have
  thrown the answer away and excluded the model. The independent review caught it.
- **A headline that flattered.** Gemma's 2 of 100 looked like a lead; reading its saved
  answers showed all 16 of its valid records repeat the prompt's example. Claude's own first
  reading of the answers also overstated how the models failed; the independent review
  checked each claim against the saved answers and corrected it. The report's
  summary also said Gemma "sent the rest to human review" when the rest were unreadable;
  that sentence is fixed.
- **A borrowed figure nearly steered the choice.** Claude's first recommendation quoted a
  3.9 GB training-memory estimate from another project; the project's own memory test had
  measured 6.4 GB. The review caught it before the owner saw it. The comparison tool's first
  review found seven serious problems, among them ways stale or mismatched numbers could
  have reached the table; it now re-scores every saved answer and refuses to publish on any
  mismatch.
- **The end-to-end check found gaps nobody had noticed.** Four learning entries lacked
  the lesson and recap the project's rules require, and the wiring table named a file that
  never existed. Its own first version could also pass a tool that silently did nothing;
  review caught that, and committed outputs are now deleted in the fresh copy so each tool
  must write them again, byte for byte.
- **A checker that read nothing.** The coverage check for slice 2's tests first reported
  no gaps, but it had read zero requirements: it did not recognise the new `R2-` IDs. Run
  on a copy without the prefix, it read all 41 requirements and 108 tests and found no gaps.
- **A guessed share.** While planning slice 2, Claude set the training examples' finance
  share from a reading of the owner's words (30% to 45%). A rough word search over the exam
  then suggested it may be more than half finance. The share will now be measured by a
  script, and the examples must match it within 10 points.
- **A plan that would not have fitted.** The slice 2 plan assumed the practice run's memory
  behaviour would carry over to training lines ten times longer. The design review read the
  training software's source: this model's recurrent layers, while learning, keep a large
  running memory for every token, about 5 GB for one layer at 5,000 tokens, and a run would
  have taken about 12.5 hours. Caught on paper, before any example was written. The fix is a
  training step that reads the exam instructions without learning from them, proved by a
  small experiment before anything depends on it.
- **Nearly the same is not the same.** A faster training step gave a learning signal 3 to 4%
  away from the old one. That could have been rounding or a mistake. Comparing again
  with more precise numbers, the gap fell to about 3 parts in a million: rounding. Tests
  now hold the gap under 1 part in 1,000, on short lines.
- **A crashed run could still have been scored.** The evaluation now refuses any run
  that did not finish, and any run made on a different exam file.
- **Ten cases say little.** The 10-case practice exam scores 7 of 10, with a 95%
  interval of 40% to 89%. Every number in the report now carries its interval.
- **Time estimates.** Early deadline options suggested months; the honest estimate
  is 15 to 20 hours of the owner's time over two to three weeks. The bake-off estimate
  of 10 to 15 minutes per model was also wrong: measured on the full exam, it was about
  70 minutes for all five, EuroLLM alone about 23.

## Learn along

- `docs/learning/000-the-whole-picture.md`: the whole project in plain English, as a
  six-step story about training a junior colleague. Start here.
- `docs/learning/012-video.html`: a narrated seven-minute film of the ideas behind
  the first fine-tune (open it in a browser).
- `docs/learning/`: the owner's textbook, one entry per step, each with a lesson,
  what happened, the terms, and check questions.
- `docs/01-glossary.md`: the words, in plain English.
- `docs/00-plan.md`: the original plan and the decisions log.
- `notebook/`: one entry per training run (from the practice run on).

## Run it yourself

On an Apple Silicon Mac with Python 3.13:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest
.venv/bin/python -m lab.evaluate --gold tests/fixtures/eval-10/gold.jsonl --run tests/fixtures/eval-10/run/
.venv/bin/python -m lab.bakeoff smoke --model qwen3.5-0.8b
```

The last command downloads about 650 MB of model weights on first use.

## Ground rules this project keeps

- Public regulation text and freshly written, fictional cases only. Nothing from any
  workplace, ever; a pre-commit hook enforces it.
- Report what was measured, including failures.
- Model weights and adapters are never committed; datasets and results are.

## Credits

Built with Claude Code (Anthropic) under the Grounded Vibe Methodology. Practice
data: AI Act Evaluation Benchmark by Davvetas, Papademas, Ziouvelou and
Karkaletsis (NCSR "Demokritos", Panteion University), CC-BY-4.0. Papers and
authorities cited are listed in `docs/02-reading-list-slm-fine-tuning.md` and
`init/init-001.md`.
