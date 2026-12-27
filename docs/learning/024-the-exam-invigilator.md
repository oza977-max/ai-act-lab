# 024 — The exam invigilator: the bake-off runner

*26 December 2026. Phase 4, step 3 (P4-C02).*

## The lesson before the step

*(Added on 27 December 2026: the end-to-end check found this entry had no lesson or recap section.)*

Before five models sit the exam, we need an invigilator: a program that gives every
model exactly the same questions, under the same conditions, and records what happens. What
usually goes wrong: a model runs out of memory and takes the whole run down with it, or a
small difference in settings makes two models' scores incomparable.

## What we built

`python -m lab.bakeoff run --model <name>` gives one candidate the bake-off exam: the
same prompt (v3) and the same 100 gold cases (exam v2), one case at a time, with the
same settings (greedy, at most 400 tokens, the word pieces a model writes in, thinking off). It writes each answer
to `results/bakeoff/<name>/outputs.jsonl` the moment it arrives, and the conditions to
`run.json`. If the model cannot finish, it writes `excluded.md` saying why.

## Why it works the way it does

- **A separate process for the model.** If a model needs more memory than the laptop
  has, macOS kills it instantly, with no chance to write anything. The model runs in a
  child process; the runner (the parent) survives and records the exclusion with the
  last memory reading. Think of the invigilator outside the exam room.
- **Every answer saved at once.** A crash at case 80 keeps the first 79 answers.
- **The exam is pinned.** The prompt and the exam file are checked by their
  fingerprints before any model starts, so a quietly edited file is refused.
- **Only complete runs are scored.** The evaluation now refuses a run that crashed,
  was stopped or was only a trial.
- **Repeatability is checked, not assumed.** `python -m lab.bakeoff compare-runs A B`
  checks that two runs were made under identical conditions and reports how many
  labels match (BO-7).

## What went wrong, and how it was caught

- **One odd character could have excluded a model.** Model answers can contain rare
  Unicode line-break characters. The first version split the answers file on them,
  lost the answer and would have excluded the model. Review caught it; the file is now
  split only on real newlines, with a test.
- **Failed runs could still be scored.** A crashed run's partial answers would have
  produced a score. Review caught it; the evaluation now checks the run's status.
- **A user name in a public file.** An error message from a missing model folder
  included the laptop's home folder, and so the user name, which would have reached a
  committed file. Folder names are now replaced with `~`, before the message is cut to
  length, as a later review pass found that order matters too.
- **My time estimate was wrong.** I said 10 to 15 minutes per model. Three-case trials
  with the real prompt measured 6 to 19 seconds per case: about 10 to 16 minutes for four
  models and about 30 minutes for EuroLLM, so about 80 minutes for all five.

## What you just learned

- Running the model in a separate process lets the runner survive a crash and say why.
- Saving each answer as it arrives means a crash loses only the case in progress.
- Pinning the exam by fingerprint stops a quietly edited prompt or exam file being used.
- A repeat run is checked for identical conditions before its labels are compared.

## Check questions

1. Why does the model run in a separate process from the runner?
2. A run crashes at case 40. What is in the run folder afterwards, and can it be scored?
3. What must be the same for two runs to count as a repeat?
