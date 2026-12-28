# 033: Reading a training run (the memory test and the tracer)

*28 December 2026. Chunk P5-C01, second part. Your guide for every run from here on.*

## The lesson before the step

Two practice commands come before any real training:

- **The memory test** asks one question: does training fit on this Mac? It takes 10
  learning steps on the lines with the longest learning part, the hardest case for
  memory. You write your prediction first, then run it.
- **The tracer** is a "tracer bullet": a short run that goes through every stage once.
  It trains 20 steps on twelve practice examples, saves two copies of what it learned,
  and lets us score a copy with the real exam runner. If a stage is broken, the tracer
  shows it now, before a run that takes over an hour.

Neither counts as one of your four training runs. The twelve practice examples are
written for tests only and are never training data.

What usually goes wrong: the run is stopped for memory; one stage of the pipe (saving,
scoring) fails after training worked; or the numbers on screen are misread. This
entry is about the last one.

## How to read the lines on screen

Each step prints one line, for example:

```
step 10: loss 0.31, validation loss 0.52, memory 5.3 GB, 5.8 s
```

### The loss lines

- **Loss** (training loss) measures how surprised the model was by the answer it was
  shown at this step. Lower means it predicted the answer better. It is measured only
  on the answer record, never on the instructions or the case.
- **Validation loss** is the same measure on examples the model never trains on. It
  appears only on some steps (every 10 in the tracer, every 50 in a real run).
- **One step's loss jumps about.** With one example per step, an easy example gives a
  low loss and a hard one a high loss. Read the trend over many steps, not one line.
- **The healthy pattern:** both losses fall, quickly at first, then slowly.
- **Training loss falls while validation loss rises:** the model is starting to learn
  the training examples by heart instead of the skill. Note it in the notebook. We
  watch validation; we never use it to pick a copy (R2-TR-5).
- **`nan` or a loss that climbs for many steps in a row:** something is broken. Stop.

`loss.csv` keeps every line (step, train_loss, val_loss, peak_memory_gb, seconds), so
you can look back after the run.

### The memory figures to watch

There is one memory limit: **6.5 GB**. The guard stops the run above it, to stop
training before the Mac runs short. It watches only the training process: other open
apps use memory too, so close the heavy ones (browsers with many tabs) before a run.

The guard watches two figures, because each can miss what the other sees:

- **memory** on the step line is the **physical footprint**: everything the Mac counts
  against the training process, including memory the graphics chip uses and memory mlx
  keeps for reuse. The guard reads it four times a second.
- **peak_memory_gb** in `loss.csv` is **mlx's own peak** for that step. It catches a
  spike shorter than a quarter of a second.

In the tracer smoke run mlx's peak (3.95 GB) was higher than the footprint the guard
had read (3.49 GB); in the spike it was the other way round. So the guard stops the
run if *either* figure goes above 6.5 GB.

Memory follows the **learning part** of a line (the case, the end of the prompt and the
answer), not the 4,542 tokens of instructions, which are read without learning. That
is why the memory test uses the lines with the longest learning part.

### Seconds per step

About 2.5 seconds for a training step on the practice lines (about 5.4 before the
[speed-up](034-doing-the-same-work-once.md)); a step that also runs validation takes
longer. Multiply by the steps to estimate a run: 900 steps at 2.5 seconds is about 38
minutes, plus about 5 minutes of validation. Longer real examples would add to that.

## When to stop a run

- **The guard stops it for you** above 6.5 GB. The record says `stopped-memory` and
  which figure was over. That is a result, not a failure: write it in the notebook and
  follow the fallback you chose (6 layers, then 4, then 1).
- **Stop it yourself with Ctrl-C** if the loss shows `nan`, if the loss climbs for many
  steps in a row, or if the Mac becomes unusable. The record says `stopped-owner`.
- **Do not stop** because one step's loss jumped, or because validation loss rose once.
- **Never edit** a run's files to tidy a result. A stopped run is recorded as stopped.

## Your commands

1. Write the memory-test notebook entry, `notebook/2026-12-29-01.md` (use the date you
   run it), starting with exactly:

   ```
   memory-test: 01
   change: none
   ## Prediction
   ```

   Under it, in your own words: will 6 layers fit under 6.5 GB, and roughly what peak
   and how many seconds a step do you expect? The command refuses to run without it.

2. Run the memory test (about 2 minutes):

   ```
   .venv/bin/python -m lab.train memory-test --lines fixture
   ```

   It writes `results/training/memory-test-01.json` and adds a result section under
   your prediction. Compare the two. Every attempt that ends, even one stopped with
   Ctrl-C or by the guard, is recorded. To try again, write a new entry headed `memory-test: 02`, with its own
   prediction; the command refuses until it exists.

3. Run the tracer (about 3 minutes):

   ```
   .venv/bin/python -m lab.train tracer --steps 20 --save-every 10
   ```

   It works in `work/tracer/`, which is never committed. Claude then scores its last
   copy on 5 exam cases in trial mode. A trial report is marked "not evidence": 20
   steps on twelve practice examples prove the pipe works, not that the model learned.

## What went wrong, and how it was caught

- **The guard had a blind spot.** The first real tracer (2 steps) showed mlx's own peak
  above the footprint the guard had read once a second. A short spike could have
  passed unseen. The guard now reads the footprint four times a second and also stops
  on mlx's own peak, and a test proves each figure alone can stop a run.
- **The spike had used the older exam prompt** (entry 032); its numbers were rerun
  with the real one before anything was built on them.

## What you just learned

- A tracer run checks every stage of the pipe cheaply before an expensive run.
- Loss is a trend over many steps; one line means little.
- Two memory figures, one limit: 6.5 GB on either stops the run.

## Check questions (write your answers under each)

1. The training loss falls but the validation loss rises for a while. What might be
   happening, and what do you do?

   Your answer:

2. Why can mlx's own peak be higher than the footprint the guard read, and why do we
   guard both?

   Your answer:

3. The guard stops a run for memory. Is that a failed run? What goes in the notebook,
   and what do you try next?

   Your answer:
