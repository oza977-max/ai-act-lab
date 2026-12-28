# 37. Ten out of a hundred

*Phase 6, chunk P6-C02. Slice 2.*

## What we are doing, and why

Claude writes the training examples in batches of 100. The checker from entry 035 catches broken
ones. It cannot tell whether an answer is *right*. Only a person can, so the owner judges ten from
each batch.

## Why ten, and why at random?

Think of tasting soup: one spoonful is enough if the pot was stirred. Picking at random is the
stirring. If Claude chose the ten, it could choose the ones it was sure of.

The computer draws them from a recorded starting number, called a **seed**. Anyone can repeat the
draw and get the same ten.

## The rule, fixed before the first batch

| Wrong out of ten | What happens |
|---|---|
| 0 | The batch is accepted |
| 1 | That answer is corrected, then the batch is accepted |
| 2 or more | The whole batch is rewritten, and ten new ones are drawn |
| 2 or more again | All writing stops until the owner decides what to do |

Why rewrite everything after two? Two wrong in ten suggests a fault in how the batch was written,
so more are probably hiding among the 90 nobody looked at.

## What ten can miss

| Really wrong in the batch | Chance the check rejects it |
|---|---|
| 5 of 100 | 8% |
| 20 of 100 | 64% |
| 40 of 100 | 96% |

So the check catches a bad batch, not every bad example. It is a smoke alarm, not an inspection.

## What usually goes wrong

- **Checking only the first ten.** Writers are often more careful at the start.
- **Fixing the ones you saw** and assuming the rest are fine.
- **Agreeing because the answer looks confident.** Read the case and decide before you read the
  answer.

## What you just learned

1. Why does the computer choose the ten, and not Claude?
2. Two of the ten are wrong. Why not just correct those two?
3. All ten are right. Does that prove all 100 are right?

<details><summary>Answers</summary>

1. Claude might pick the ones it is sure of. A random draw has no favourites.
2. Two errors in ten suggest many more among the 90 nobody checked.
3. No. A batch with a few wrong answers often passes.

</details>

---

*Developed using the Grounded Vibe Methodology*
