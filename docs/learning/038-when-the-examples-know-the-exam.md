# 38. When the examples know the exam

*Slice 2, between P6-C02 and the first training runs.*

## What we were doing, and why

Before training on the first 200 examples, we checked them against the exam once more. The
checker from entry 035 compares *wording*. Every example passed it easily. But wording is not the
only way to copy. An example can tell the same story as an exam case in completely different words.

## What usually goes wrong

This is called **leakage**: something from the test finds its way into the training material. A
model trained on leaked cases can score well on the exam without having learned anything it could
use on a new case. The score then measures memory, not judgement. Leakage is one of the most common
ways a published result turns out to be wrong, and it is often invisible to word-based checks.

## What we found

A separate agent, one that wrote no examples, read every example against every exam case by
meaning. It found 74 examples that retold exam cases. The writer never saw the exam. The likeliest
cause is that Claude wrote both from the same rulebook and reached for the same obvious scenarios.

## What you decided

1. **Replace them, rather than score around them.** The writer rewrote all 74 in new settings,
   still without seeing the exam.
2. **The bar: close retellings only.** A second check found that most remaining links were the
   *same rule with the same kind of deciding fact* in a different setting. You decided those may
   stay, because teaching the rules is the point of the examples. Only an example that retells an
   exam case must go.

The close retellings went 74, then 18, 3, 1 and 0 over four rounds of rewriting and checking.

## The idea to keep

A test is fair only if the student has not seen its questions. "Not the same words" is not enough.
What matters is whether the training material would hand over the answer to a specific exam case.
Because some link between examples and exam is unavoidable here, the exam will be scored twice:
once on all 100 cases, and once on only the cases with no close neighbour among the examples.

## What you just learned

- Leakage is test material getting into the training material, and it inflates scores.
- A wording check cannot catch it. A check by meaning can, but it is a judgement call.
- Where you draw the line (retelling or same rule) is a decision, and it should be written down
  before any score exists.

## Check questions

1. Why did the wording check pass examples that retold exam cases?
2. Why is it acceptable for an example to share a rule with an exam case, but not to retell it?
3. Why report the exam score twice, on all cases and on the "clean" cases?
