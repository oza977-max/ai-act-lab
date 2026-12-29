# 40. Reading the same examples five times

*Slice 2, P6-C11: the third early look (decision D-S2-30).*

## What we were doing, and why

The first two looks (46 and 45) suggested the model was not getting enough training per example.
So we changed one thing: the same 200 examples, read 5 times instead of 2. You predicted "about the
same, 45 to 55" before training.

## What usually goes wrong

- **Too many passes and the model memorises.** It starts reciting its examples instead of learning
  the rule. The sign is a training loss near zero while the exam score stalls.
- **Calling an 8-point gain a win.** With 100 exam cases, the bar we set was 10 to 15 points.

## What happened

| | 2 passes | 5 passes |
|---|---|---|
| Exam score | 45 | **53** (43% to 62%) |
| On the 47 clean cases | 21 | 26 |
| Answers stuck in a loop | 17 | 3 |
| Sent to human review | 0 | 5 |
| Training time | 11.6 min | 29.0 min |
| Training loss, last pass | 0.33 | 0.06 |

- **Your prediction was right.** 53 is inside 45 to 55.
- **The loops nearly went away**, which is most of the gain: more answers were readable.
- **It began to use "needs human review"**, but still got no prohibited case right, and it now calls
  most minimal cases high-risk.
- **The loss of 0.06 is a warning.** The model nearly knows its 200 examples by heart, so more passes
  on these same examples will not take it much further.
- The gain (8) is below the bar, so "more passes helped" is not claimed.

## The idea to keep

**Passes help a model settle, but they cannot teach what the examples do not show.** Once the loss is
near zero, the next gain has to come from somewhere else: more examples, or more of the model trained.

## What you just learned

- Your guess was the right one this time, and it was written down first.
- More passes fixed the looping but not the hard distinctions.
- A loss near zero means memorising, not mastering.

## Check questions

1. Why does a training loss of 0.06 make more passes on the same 200 examples unlikely to help?
2. The score rose 8 points. Why do we still not claim more passes helped?
3. The model now calls 12 minimal cases high-risk. Is that a safer mistake for a bank, or a costly one?
