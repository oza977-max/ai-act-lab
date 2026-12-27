# 029 — Slice 2 test cases: how we will know each promise is kept

*27 December 2026. Slice 2 test cases, before any slice 2 code.*

## The lesson before the step

A test case is a promise, written before any code, of how we will know one requirement is
met. Each one names a concrete input, what the result must contain, and what it must *not*
contain. Writing them first does two jobs. It tells the builder exactly what "done" means.
It also exposes requirements that cannot be checked, which is far cheaper to fix now than
after the code exists.

Three kinds of test do most of the work in slice 2:

- **Boundary tests.** Mistakes hide at the edges of a limit, so test just inside and just
  outside it: 74 versus 75 cases answered, 6.50 versus 6.51 GB of memory, 164 versus 165
  boundary examples.
- **Decision tables.** When a rule combines several conditions, list the combinations and
  the answer each must give. The rule that picks the adapter, and the rule that gives each
  goal a verdict, are tested this way.
- **Property tests.** Some things must hold for *any* input, not only the examples we
  thought of. Shuffling the table of scored copies must never change which copy is chosen;
  splitting the examples must never lose or duplicate one.

What usually goes wrong: tests that only try the happy path, and tests written in vague
terms ("a valid set") that no one can fail.

## What we did

Before writing tests, Claude checked all 38 slice 2 requirements and found six issues
(`test-cases/requirements-health-report-002.md`). Two mattered:

- The goal's third condition said "a gain over the untrained model" without saying a gain
  in what. It is now the paired difference in tier accuracy from slice 1, with only "met" or
  "not met" as its verdict.
- One rule said the test set could not be read in any way during training, yet the test cases
  are written and checked during that time. It now says the test set may not be *scored* or
  used to choose anything before the final test.

The four small ones: a crashed run with no scored copy does not count towards the limit of
4; a batch that fails its spot-check twice goes to you; "the seven labels" now names the seven
groups; and the near-copy check against the test set moved to where the test set exists.
You approved all six fixes.

Then 108 tests were written across the five areas, in
`test-cases/test-cases-002.md`: 38 for training examples, 32 for training runs, 15 for the
test set, 16 for measuring the result and 7 for the steps you run. Every requirement has at
least one; every Must requirement has one with both a "must contain" and a "must not contain";
every test traces up the impact map to a goal. Eight are also property tests, one also a
security test (a planted instruction inside a description must not change the label).

## What happened

You approved all five areas as drafted.

## What went wrong and how it was caught

- The project's coverage checker reads requirement IDs like `TD-1`, but not the round-2 form
  `R2-TD-1`. Its first run reported zero requirements and zero tests, which looked like a
  pass. Claude noticed the zero, ran it again on a copy with the `R2-` prefix removed, and got
  the real answer: 41 requirements, 108 tests, no gaps. An empty result is not a clean result.
- When asking for your approval, Claude gave per-area counts that were slightly wrong (39, 29
  and 18 instead of 38, 32 and 16). The tests themselves were right; the counts above are
  taken from the file.

## What you just learned

- A test case names a concrete input, what must appear and what must not, before code exists.
- Boundary tests sit just inside and just outside every limit.
- Decision tables test rules with several conditions; property tests check what must hold
  for any input.
- A checker that finds nothing may have looked at nothing: check that it read what you think.

## Check questions

1. The adapter rule needs at least 75 of 100 cases answered. Which two values would you test,
   and why those?
2. Why does the test of the adapter rule include a copy that answers 74 cases at 95%?
3. A checker reports "0 problems in 0 requirements". Is that a pass? What would you do next?
