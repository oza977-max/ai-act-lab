# 030 — The slice 2 build plan: how training and measuring will be built

*27 December 2026. Slice 2 technical specification, before any slice 2 code.*

## The lesson before the step

The requirements say *what* must happen and the tests say *how we will know*. The build plan,
or technical specification, says *how it will be built*. It records each design choice with
its reason (an "architecture decision record", or ADR) and splits the work into chunks small
enough to finish and test in one sitting.

Two ideas guide it:

- **Tackle the biggest risk first.** If one thing could sink the slice, test it before
  building anything that depends on it.
- **Reuse what already works.** Slice 1's runner and evaluation produced every bake-off
  number. If slice 2 scored trained models a different way, before-and-after would compare
  two different rulers.

Four new words for this step:

- **Learning rate:** how big a step the model takes each time it learns from an example.
- **Epoch:** one pass through all the training examples.
- **Rank:** the size of the LoRA add-on (the adapter).
- **Token:** the unit a model reads, roughly three quarters of a word.

## What we did

Claude counted the exam instructions with the model's own tokenizer: about 4,550 tokens. So
every training example, which must carry the same instructions (R2-TD-7), is about 5,000 tokens.
The practice run's examples were far shorter and still peaked at 6.4 GB. That makes memory and
training time slice 2's biggest risk, so the first chunk (P5-C01) is a small end-to-end test:
build one training line, check it matches the exam token for token, train 20 steps, save a copy,
score it, and measure memory and minutes per step.

You chose the training settings:

- Learning rates 5e-5, 1e-4 and 2e-4 for runs 1 to 3, centred on the practice run's 1e-4.
- 2 epochs (900 steps), with copies saved at 300, 600 and 900.
- Rank 8, scale 20, as in the practice run.
- If the examples don't fit: fewer layers first; if still too big, you get to approve a
  shorter exam prompt, used for both training and the exam, with the untrained model re-scored
  so before and after stay fair.

Four documents went into `specs-002/`: the shared rules, the design, a one-page overview and the
build plan. The plan has four phases, P5 to P8 (slice 1 used P1 to P4):

- **P5:** the end-to-end test.
- **P6:** example tools and five batches.
- **P7:** run tools, the selection rule and four runs.
- **P8:** the sealed test set, the final report and an end-to-end check of both slices.

Key design choices:

- Near-copies are found by word-triple overlap, threshold 0.5.
- The test set is sealed in code: scoring it early is refused, and every use is logged.
- The adapter is chosen by one function, and its rule is committed before any score.

## What happened

You approved all four documents. A coverage check confirmed every requirement appears in the
design and every one of the 108 tests is assigned to a chunk.

## What went wrong and how it was caught

Nothing failed, but one risk nearly went unnoticed. The October practice run fitted in memory,
so it was tempting to assume training would fit again. Counting the exam prompt's tokens showed
each slice 2 example is many times longer than a practice example. The plan now measures memory
first and has the fallback decided before the numbers arrive.

## What you just learned

- A build plan records how things will be built, each choice with its reason, in small chunks.
- The riskiest assumption is tested first, before anything depends on it.
- Reusing the same scoring code keeps every number comparable, from bake-off to final.
- Fallbacks are decided before the measurement, so they cannot be bent to suit it.

## Check questions

1. Why must the training examples carry the same instructions as the exam, even though it makes
   them long?
2. Why is the first chunk a tiny end-to-end run rather than the example-checking tools?
3. What would go wrong if trained models were scored with different code from the untrained one?
