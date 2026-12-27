# 028 — Planning slice 2: what "train and measure" must do

*27 December 2026. Slice 2 requirements, before any slice 2 code.*

## The lesson before the step

Slice 1 built the exam and chose the model. Slice 2 trains the model and measures whether
training helped. Before any of that is built, the same first step as in October comes
back: write down, in sentences someone could check, what the slice must do. That document
is `requirements/requirements-002.md`.

Why a new document rather than editing the old one? Slice 1's requirements are built and
tested. Its tests point at that text. Changing it now would leave finished work pointing at
words that have moved. So slice 2 gets its own round, with IDs that start `R2-`, and a short
section saying how it relates to slice 1.

Three ideas carry most of this step:

- **Fine-tuning teaches a behaviour, not facts.** The examples teach the model to read a
  description, place it on the right side of each line in the Act, fill the record and decline
  when it should. Dates stay in the lookup table.
- **Decide the rules before you see results.** How many runs, which saved copy goes to the
  final test, what counts as "met": all written down now. A rule picked after the results
  are in tends to be the rule that makes them look good.
- **The final test is touched once.** The 100-case exam (the gold set) will be used again and
  again to choose settings, so its scores drift upward from tuning to it. The quotable number
  must come from fresh cases nothing was tuned to.

What usually goes wrong: training data that quietly copies the test, choosing settings by
peeking at the test, and reporting the best of many tries as if it were the only one.

## What we did

You made sixteen decisions (D-S2-1 to D-S2-16 in `docs/00-plan.md`). The main ones:

- 500 training examples written by Claude, leaning to the hard lines, with about 15%
  "needs human review", checked by the record rules, a near-copy check and your spot-checks
  of 10 per batch of 100.
- At most 4 training runs: three learning rates, then one follow-up. You start each run.
- Three saved copies per run, each scored on the exam. A rule fixed now picks the one for the
  final test: among copies answering at least 75% of cases, the most accurate on what it answers.
- 100 fresh test cases, drafted only after the training set is frozen, used once. If the
  result misses goal G-1, it is published as measured, and any retry needs another fresh set.
- Each G-1 target reads "met", "met, not proven" (when the interval dips below the target) or
  "not met".

The document has 38 requirements in five areas, plus three items held for later (the
shipping work, a 2B comparison, and a judge model). Every requirement traces to a deliverable
in the impact map, and the automatic checks for that trace, the risk file and the persona all
passed.

## What happened

You approved each of the five areas as drafted, then the whole document. The impact map's
line for the training set was updated: it had said about 2,000 cases filtered by a judge
model, which your decisions replaced.

## What went wrong and how it was caught

Claude first set the training examples' finance share at 30% to 45%, as a reading of "about
the same finance lean as the exam". Before finishing, a rough word search over the exam (a
script; Claude did not read the cases) suggested the exam may be more than half finance. So
the guess could have been well off. You chose to measure it instead: a keyword script will tag
the exam's cases by sector, and the examples must match its finance share within 10 points.

## What you just learned

- A new slice gets a new requirements round, so built work keeps pointing at unchanged text.
- Rules for choosing and judging are fixed before results exist, and written into the
  requirements, so they cannot bend to fit the numbers.
- The exam you tune on and the test you report on are different sets; the test is used once.
- A number you are guessing (the finance share) is better measured, even roughly.

## Check questions

1. Why does slice 2 have its own requirements document instead of adding to slice 1's?
2. The gold set will choose the learning rate. Why can its score not be the reported result?
3. Suppose the final test shows 88% correct on answered cases, with an interval of 80% to
   94%. What verdict does the report give for the 90% target, and why?
