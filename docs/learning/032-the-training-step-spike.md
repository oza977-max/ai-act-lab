# 032: The spike: proving the training step before building on it

*28 December 2026. Chunk P5-C01, first part. Full numbers in `notebook/2026-12-28-01.md`.*

## The lesson before the step

A **spike** is a small, throwaway experiment that answers one risky question before you
build on top of it. What it produces is knowledge, not product code.

Our risky question came from the design review. Every training line starts with the
4,542-token exam instructions. Learning from all of it would not fit in 8 GB. So the plan
was a training step of our own:
1. Read the instructions without learning, the way the model reads during the exam, and keep its memory of them (the **cache**).
2. Then learn from the case and the answer only, continuing from that memory.

What usually goes wrong:
- The software refuses the carried memory in training mode.
- Or it accepts it but computes the learning signal (the **gradient**) wrongly. The loss still looks fine while the model learns nonsense.
- Or memory blows up and freezes the Mac.

## What we did

1. **Token check.** The training line's first 4,800 tokens are exactly the exam runner's. So we train on exactly what we measure.
2. **Gradient test.** On a short line, we computed the learning signal two independent ways: our two-part step, and one plain pass that treats the instructions as fixed.
   - In 16-bit numbers they differed by about 5%. That was a real puzzle: a bug, or rounding?
   - Rerun in 32-bit numbers, they agreed to 4 parts in a million. The logic is right; 16-bit rounding made the gap.
3. **A few training steps on the full 4,904-token line,** with a watchdog that stops the run above 6.5 GB:
   - 4 layers: 4.5 GB, 5.8 seconds a step.
   - 6 layers: 5.3 GB, 5.8 seconds a step.
   - 8 layers: stopped by the watchdog.

   The loss fell every time.

## What went wrong, and how it was caught

- **The first gradient test failed.** We did not loosen the threshold. We changed one thing, the number precision, and the gap fell from 5% to 0.0004%. That separated rounding from a real bug.
- **The first full-length run hit the watchdog.** Measuring showed why: mlx keeps memory it has finished with for reuse (its **buffer cache**), 3 to 5 GB here, and the Mac counts it. Capping that cache is now part of the design.
- **The first runs used the wrong exam prompt.** The spike read the older v2 prompt; the runner uses v3. It was caught while reading the runner's code for the next step, and everything was rerun. The conclusions held, but the recorded numbers are now the real ones.
- **8 layers do not fit,** even with the cap. Each trained layer costs about 0.9 GB for this line.

## What you just learned

- A spike turns the riskiest guess into a measurement before anything depends on it.
- When two calculations disagree, change one thing at a time to find out why. Here it was the precision.
- Memory has more than one figure. mlx's own count missed the cache it keeps; the watchdog sees everything the process holds.

## Check questions

1. Why does memory grow with the case and answer, but hardly with the 4,542 instruction tokens?
2. The 16-bit gradients differed by 5%. Why was that not proof of a bug?
3. Why does the watchdog read the physical footprint rather than mlx's own peak?
