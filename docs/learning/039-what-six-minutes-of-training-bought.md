# 39. What six minutes of training bought

*Slice 2, P6-C10: the early look (decision D-S2-28).*

## What we were doing, and why

Before writing all 500 examples, you wanted to know whether training helps at all, and whether more
examples help more. So the model was trained twice with identical settings: once on batch 1 (100
examples), once on batches 1 and 2 (200). Only each run's final copy sat the exam. You wrote down
your predictions first: 90 and 95 out of 100.

## What usually goes wrong

- **Judging by the training loss.** Loss measures how well the model copies its examples, not how
  well it judges new cases. It can fall while the exam score stays put.
- **Reading a small difference as a trend.** With 100 exam cases, two scores a few points apart are
  the same score. That is why the bar was set beforehand: "more helped" only with a gap of more than
  about 10 to 15 points.
- **Explaining away a missed prediction.** The point of writing it down first is to keep the miss.

## What happened

| | Untrained | 100 examples | 200 examples |
|---|---|---|---|
| Exam score | 0 | **46** | **45** |
| On the 47 "clean" cases | — | 22 | 21 |
| Training time on your laptop | — | 5.9 minutes | 11.6 minutes |
| Training loss, second pass | — | 0.41 | 0.33 |

- **Six minutes took the model from 0 to 46.** It learned the *format*: valid records, real
  articles, no dates. That alone is a large step; untrained, it could not write a usable answer.
- **It did not learn the *judgement*.** In neither look did it get one prohibited or needs-human-review
  case right, and it never sent a case to human review, although the examples included both. A
  yardstick: always answering "high-risk" would score 35, so 46 is a modest step past guessing the
  commonest tier. With 100 examples it defaulted to
  "transparency-only"; with 200 it spread its answers better and was right more often when readable.
- **A new failure appeared.** With 200 examples, 17 answers got stuck repeating a phrase until the
  length limit. The practice run showed the same thing at its halfway copy: a model that has half
  learned a pattern can loop.
- **No clear gain from doubling the examples.** By your rule, "more examples helped" is not claimed.
- **The clean score matches the full score** (22 of 47 is 47%, close to 46%), so the result is not
  inflated by examples that resemble the exam.

## The idea to keep

**Format first, judgement later.** A small model picks up the shape of an answer quickly. The
distinctions inside it take more learning. When more data does not help, the next question is
whether each example is being learned enough: two passes is light. That is a guess to test with a
new run and a new prediction, not a finding.

## What you just learned

- Training made a real difference (0 to 46) in minutes on a laptop.
- A lower loss did not give a better score; the exam is the measure.
- Doubling the examples did not clearly help at this amount of training.
- A missed prediction is a result, and it stays in the notebook as written.

## Check questions

1. The loss fell from 0.41 to 0.33 but the score went from 46 to 45. Why is that possible?
2. Why was "more examples helped" not claimed, even though the 200 look answered "minimal" correctly
   7 times and the 100 look never did?
3. What is the difference between the model learning the *format* and learning the *judgement*?
