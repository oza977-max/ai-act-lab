# The story so far

*A plain-English recap of the whole project, from the start, kept up to date at
every milestone. Read this first after a break. Last updated: 2026-12-23.*

## The idea in one sentence

Teach a small AI model, running on an ordinary laptop, to read a description of
an AI system and say where it falls under the EU AI Act: banned, high-risk,
transparency only, minimal, out of scope, or "a person should look at this".

## Think of it as hiring a junior colleague

| Phase | In the analogy | Status |
|---|---|---|
| 1. The marking machine | Build a fair way to mark the junior's work | Done |
| 2. The rulebook | Write down how decisions are made | Done |
| 3. The exam | Write 100 questions with a checked answer key | Done: built and re-checked |
| 4. Pick a candidate | Five small models sit the exam; choose the best | Base model chosen: Qwen3.5-0.8B; whole pipeline checked end to end |
| Later: training | Teach the winner, then make it sit the exam again | Later |

---

## Phase 0: deciding before building

Before any code, everything was written down so the goalposts could not move:

- **The goal, as numbers:** when the model answers, it is right at least 90% of the
  time; it answers at least 75% of cases; and it beats the untrained model by more
  than luck could explain.
- **The rules:** 45 testable requirements and 64 test cases, written before code.
- **A design review:** five independent reviewers found 59 problems in the plan,
  all fixed before building started.

## Phase 1: a model on the laptop, and a fair marker

**The project skeleton.** Folders, tools, and a guard that blocks any workplace
name from reaching this public repository.

**A real model on the Mac.** A small open model, Qwen, with 0.8 billion
*parameters* (the numbers inside the model that hold what it knows). We use a
*4-bit* version, where each number is stored compactly: 652 MB in total, answering
in about 1.6 seconds. Untrained, its answers were wrong and garbled.

**The practice fine-tune, run by the owner.** About 300 labelled public examples.
The words that matter:

- **Fine-tuning:** showing a model examples with correct answers, so it adjusts its
  numbers to answer like them.
- **LoRA:** instead of changing all 0.8 billion numbers, attach a small add-on (an
  *adapter*) and train only that: 0.24% of the numbers, a 7.2 MB file. That is how
  training fits on a laptop.
- **Loss:** a score for how wrong the model's guesses are. Lower is better. Training
  means nudging the numbers, over and over, to make it smaller.
- **Training loss vs validation loss:** training loss is measured on the examples the
  model studies; validation loss on examples it never studies. The second is the
  honest one, because a model can memorise what it studies.
- **Steps and batch size:** one step looks at a few examples and nudges the numbers
  once; batch size is how many examples per step.

What happened: validation loss fell from 1.00 to 0.15 in 300 steps (12 minutes,
peak memory 6.4 GB), and the model went from 5 to 16 right out of 20 unseen
examples. **The lesson:** halfway through, the loss already looked excellent, yet
every answer was broken; the model looped, repeating article numbers. A good loss
is not a good result. You have to read real answers, which is why everything
since has been about a strict exam.

**A strict marker.** A missing field, a second sentence, or any date in an answer
counts as wrong. Every score carries an honest range: "7 out of 10" really means
"somewhere between 40% and 89%", which is why the real exam has 100 questions.
Cited articles are checked against the real law, including the July 2026 changes.

## Phase 2: the rules

**The rulebook ("labelling guideline").** Six possible answers, a fixed order of
questions, 18 worked examples, and four owner decisions, such as: when something
is not stated, assume the normal case; and a system in a high-risk area only
escapes "high-risk" if the description clearly says it does a small, harmless task.

**The prompt.** The instructions the model reads before each case, generated
automatically from the rulebook, so the two can never disagree.

**The dates table.** When each rule applies, checked against the EU's Official
Journal. The model never learns dates, because laws change; the table can be
updated in a minute. (For example, two new bans started on 2 December 2026, a date
the table already held.)

**Rulebook v2 (December).** The Commission's final guidance on transparency said
AI-written summaries must be marked as AI-made; our first rulebook had read them as
exempt, and had flagged that reading as provisional. The rulebook and the prompt
moved to v2 the same day, every exam case was re-checked under it, and two exam cases
changed their transparency flag.

## Phase 3: the exam (done)

**The exam tools** check every case and every judgement and refuse anything
inconsistent, naming the problem.

**The exam itself.** Claude writes a made-up case with a suggested answer; the
owner checks it. The owner chose a finance-heavy exam (their field), and chose to
let Claude decide the clear-cut cases while the owner judges every tricky one.
Every case records who decided it: the owner 45, including all 32 hard ones; Claude 55
(exam v1; after the re-check, exam v2 has 46 and 54, with 33 hard cases).

**The exam is built (December).** All 100 cases passed every quota and were
fingerprinted. A legal review found no wrong tier or route, but some invented company
names turned out to belong to real firms; every name was replaced with a coined
word. The owner changed none of the drafted answers they judged, so a blind re-check of 20
cases, done at least two days later without seeing the answers, will measure how
consistent the labels really are.

**The blind re-check (26 December).** Three days later the owner answered 20
random exam cases blind, shuffled under neutral names so nothing hinted at the
answers (an early version listed them in exam order, which did hint; the review
caught it before any answer was given). Same answer on 19 of 20: kappa 0.92, with
a range of 0.74 to 1.00 because 20 cases is a small sample. The target of 0.8 is
met, though not proven. 12 of the 20 had been decided by Claude, so for those the
check compared the owner's blind answer with Claude's: they matched on all 12, and
on 7 of the 8 the owner had judged before. The one difference, a landlord's tenant-screening tool using credit reports,
was settled as high-risk: the Act's recital 58 names housing as an essential
service that credit scoring decides, and the Commission's draft guidance (not yet
final) defines creditworthiness the same way. That became a rule (rulebook v3). To keep the
exam's agreed mix, one plain credit case was swapped for a new hard one (scoring
debts people already owe, which the law leaves open): exam v2. Phase 3 is done.

## Phase 4: choosing the base model (now)

**The candidates are checked (26 December).** Five small models will sit the exam:
Qwen3.5-0.8B, Llama 3.2 1B, Gemma 3 1B, EuroLLM-1.7B (the EU-built one, in its newer
2512 release, shrunk to laptop size on the Mac itself because no trusted copy existed)
and MiniCPM5-1B, a newer model added because it met the same rules. OLMo was dropped:
its only copies were flawed. Every weights file was checked against its published fingerprint (for EuroLLM, the
developer's original, before we shrank it). All five load in about 2 seconds and use at most 1.2 GB of memory. None
writes a correct answer yet, which is normal before training.

**The licence rules are approved (26 December),** before any model sits the exam. Three
must-haves (commercial use, sharing a fine-tune, the intended use allowed) and four
nice-to-haves. MiniCPM5 and EuroLLM pass outright; Qwen, Llama and Gemma pass with
written conditions; none is excluded. The reviews caught that Qwen's October practice
score had to be disclosed, and that one rule had been applied unevenly.

**The exam runner is built (26 December).** It gives each model the same prompt and the
same 100 cases in a separate process, saves every answer at once, and records why a
model is excluded if it cannot finish. Three-case trials worked for all five models:
6 to 19 seconds per case, at most 2.1 GB of memory, so about 80 minutes for all five.
Reviews caught that one rare character could have excluded a model and that a crashed
run could still have been scored.

**The bake-off is run (27 December).** You ran all five models on the full exam. Untrained,
none can do the job reliably: at most 16 of 100 answers were valid records, four scored
0 of 100 and Gemma 2 of 100, and all of Gemma's valid records repeat the prompt's example.
Each fails in its own way (contradictory fields, loops, essays, never starting a record).
A repeat of Gemma gave identical answers, so its score did not change between the two runs.

**You chose the base model (27 December).** A comparison table, rebuilt from every saved
answer, sat beside Claude's recommendation, written and committed before you decided. You
asked who makes MiniCPM5-1B (OpenBMB, in China) and what switching would cost, then chose
Qwen3.5-0.8B. It is the only candidate shown to train on this Mac, and it already writes
the record's shape, though with wrong content. Reviews caught Claude using a borrowed memory
figure when your own memory test had measured one.

**Everything checked from scratch (27 December).** A fresh copy of the repository ran every
tool again with Qwen: the tests, the commit guard, the exam's rebuild, the prompt, the dates,
the blind re-check, two training steps, the full exam and the scoring. All 19 steps passed,
and Qwen gave the same 100 answers, word for word, as in the bake-off. The check also found
four textbook entries missing their lesson and recap, and a wrong file name in the wiring
table; both are fixed. Slice 1 is complete.

**Slice 2 planned (27 December).** You made sixteen decisions and approved a new
requirements document for "train and measure": 500 training examples written by Claude and
spot-checked by you, at most 4 training runs that you start yourself, and 100 fresh test cases
used once at the end. How the final adapter is chosen, and what counts as meeting the goal,
were fixed before any result. A guessed finance share was replaced by a measured one.

**Slice 2 tests written (27 December).** Before writing tests, a check of the 38 new
requirements found six problems, two of them real: "a gain" did not say a gain in what, and
a rule forbade reading the test set while it was still being written. You approved the fixes,
then 108 tests, each with a concrete input and what the result must and must not contain.

**Slice 2 build plan (27 December).** Counting the exam instructions showed every training
example will be about 5,000 tokens, far longer than the practice run's, so memory is the big
risk and the first chunk measures it. You chose the training settings (learning rates 5e-5,
1e-4 and 2e-4; 2 epochs; rank 8) and what happens if memory runs out. The plan has four phases,
P5 to P8, and reuses slice 1's scoring code for every number.

**Slice 2 design review (27 and 28 December).** Six reviewers tried to break the plan. The big
find: this model's recurrent layers keep a large running memory for every token while learning,
so 5,000-token examples would not fit in 8 GB and a run would take about 12.5 hours. You chose a
training step of our own that reads the exam instructions without learning from them and learns
from the case and answer, so the model still sees exactly the exam's words. All 19 themes were
fixed. The first build chunk is now a small experiment proving that step works.

**The spike and the training tools (28 December).** The experiment passed: our step's
learning signal matched an independent calculation to 4 parts in a million, and 6 trained
layers fit at 5.3 GB. Then the tools were built: a memory test you start yourself (it
refuses to run until you have written your prediction), a short practice "tracer" run
that trains, saves copies and scores a copy with the real exam, and a guard that stops
training above 6.5 GB. The first real practice run caught a blind spot in that guard (it
looked once a second and missed a short memory peak); it now looks four times a second
and also listens to mlx's own figure. Practice scores are marked "trial, not evidence".

**Your first two runs (28 December).** You predicted the memory test would come close to the
limit, about 6 GB. It passed at 4.78 GB. Your 20-step practice run then trained, saved and
scored a copy. The copy had learned the answer's *format* but gave the same answer to every
case: format first, judgement later.

**The same evidence, sooner (28 December).** You wanted to finish faster without weakening the
proof, so the plan kept its 500 examples, 4 runs and 100 test cases, and three things changed.
The layers that are not trained now read the exam instructions once instead of at every step:
a practice step fell from about 5.4 to 2.5 seconds, and tests show it does the same calculation, give or take rounding.
You will be able to start runs 1 to 3 with one command, after writing all three predictions.
And you will judge the test cases on a simple page that hides Claude's answer until you have
given yours.

**The example checker (28 December).** Before Claude writes any training example, a checker
decides which ones may be used: a valid answer, the right length, no dates, and not a near-copy
of an exam case or of another example. The copy limit was fixed first, so it could not be bent later.
A script also counted finance words in the exam: 66 of its 100 cases have one, so the examples
must come within 10 points of that.

**A rented large model (28 December).** Why train a small model if you could rent a big one? You
asked for that to be tested, with Claude Sonnet 5.6 on your Claude subscription. The pass mark was
saved first: right on 90% of the cases it answers, and answering at least 75% of all 100.
You guessed it would be right on 80%. It was right on **88 of the 90 it answered** (98%), so it
passed. Your untrained small model got 0 of 100 on the same exam.

Claude also wrote the exam, so be careful with that score. On the 46 answers you decided, Sonnet
answered 36 and got 35 right. The lesson: on this exam, accuracy alone is no reason to train. Privacy
could be: a small model runs on your laptop and nothing leaves it. Sonnet will also sit the
final test, after your own model has.

**The spot-check tool (28 December).** The checker finds broken examples but cannot tell whether an
answer is right. So a computer will draw ten at random from each batch of 100, and you mark each one
right or wrong. One wrong is corrected. Two or more, and the whole batch is rewritten. If a rewritten
batch fails too, all writing stops until you decide. Ten cannot prove a batch is perfect: with 5 bad
answers in 100, it would be rejected only about 8% of the time. It is there to catch a bad batch.

**The first real training (29 December).** Some exam cases had been retold by the examples, so
those examples were rewritten until no close retelling was left. You then checked ten from each
batch: all ten right in batch 1, nine in batch 2 (one corrected). Then the model was trained for the
first time on its own examples, twice: on 100 for about 6 minutes, and on 200 for about 12. It went
from 0 to **46 of 100** on the exam, then **45**. You had predicted 90 and 95. It learned to write a
proper answer but not yet to tell the tiers apart: it got no prohibited or needs-human-review case right, and never once sent a case to a
human. (Answering "high-risk" every time would have scored 35.) With 200 examples, 17 answers got stuck repeating a phrase. Doubling the examples did not
clearly help, so the next question is whether each example needs more training. So the model read
the 200 examples five times instead of two (about 30 minutes): **53**, inside your guess of 45 to 55.
The loops nearly went away and it began to send cases to a human, but it still missed every
prohibited case, and 53 against 45 is below the bar for calling it a real gain.

## What comes next

- **Next:** decide what the early look tells us: more passes or layers, or carry on to the 500
  examples. Then the freeze tool and batches 3 to 5, with your spot-check of 10 in each.
- **Then:** a memory test on the real examples, your three predictions, the four real runs and
  the final test. The before-and-after score is the project's result.

## Where to go deeper

- [The whole picture](000-the-whole-picture.md), the six-step story.
- [The film](012-video.html), seven narrated minutes on the first fine-tune.
- [The learning log](README.md), one entry per step, with check questions.
- [How this was built](../how-this-was-built.md), the method.
