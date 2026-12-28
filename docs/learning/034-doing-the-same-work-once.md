# 034: Doing the same work once

*28 December 2026. Chunk P5-C02.*

## The lesson before the step

Think of a clerk who, before every form, rereads the same 20-page rulebook. The rulebook
never changes. Most of the clerk's day is rereading.

Our training step did that. The model has 24 layers, stacked like floors: text goes in at the
bottom, and each layer works on what the one below hands up. We train only the top 6. The
bottom 18 are **frozen**: they never change. Every training line starts with the same 4,542
tokens of exam instructions, so those 18 layers did the same work, with the same result, at
every step.

The fix is to do that work once, keep it, and reuse it. The top 6 layers must still reread
the instructions at every step, because they *are* changing.

What usually goes wrong with this kind of shortcut:

- **Stale work:** reusing something that did depend on the part being trained.
- **Spoiled work:** a step scribbles on the stored copy, and every later step is slightly wrong.

Neither gives an error message. Training runs and the loss falls, but the result is quietly
wrong. So the proof matters more than the speed.

## What we did

1. **Measured first.** Reading the instructions took 3.3 of a step's 5.6 seconds.
2. **Wrote the tests before the code.** They compare the shortcut with a plain full pass: with
   different lines in turn, again after the adapter changes, and for validation.
3. **Built it, then broke it on purpose.** We put in a stale copy once and a spoiled copy
   twice. The tests caught all three.
4. **Timed the same 20-step practice run you ran.**

| | Before | After |
|---|---|---|
| Ordinary step | about 5.4 s | about 2.5 s |
| Validation, 50 lines | about 175 s (estimated from 2 lines) | 15.9 s (measured) |
| Peak memory | 4.97 GB | 4.78 GB (too close to call a saving) |
| One 900-step run | about 2 h 15 min (estimated) | about 42 min (estimated) |

The real examples may be longer than the practice ones, so the run estimates may change. The
memory test on the real lines will tell us.

## A puzzle on the way: "nearly the same" is not "the same"

The first trial's learning signal was 3 to 4% away from the old step's. A mistake, or rounding?
Training uses 16-bit numbers, which keep only two or three digits, and the two versions
do their sums by different routes. We compared again in 32-bit numbers, where rounding is tiny. With the full
instructions the gap fell to about 3 parts in a million (with one trained layer, because 32-bit
numbers take twice the memory). A real mistake would not have shrunk.

So the shortcut does the same calculation. Real training still uses 16-bit numbers, so a run's
saved copy will differ slightly from the one the old step would have made. That is why all four
counted runs use this one version.

## What you just learned

- Frozen layers give the same output for the same input, so that work can be reused.
- Work that depends on the part being trained can never be reused after a step.
- To tell rounding from a mistake, repeat the sum with more precise numbers.

## Check questions (write your answers under each)

1. Why can the bottom 18 layers' work be reused, but not the top 6 layers'?

   Your answer:

2. During validation, the top 6 layers read the instructions only once for all 50 examples.
   Why is that allowed there, but not between training steps?

   Your answer:

3. Someone shows you a shortcut that is "97% the same". What would you ask for?

   Your answer:
