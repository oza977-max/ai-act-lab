# Evaluation report: claude-sonnet-5-6

Model build: not given by the provider | Prompt: v3 | Guideline: v3 | Gold set: v2 | Run date: 2026-12-28

Exam conditions: prompt zero-shot-v3 (68a5cc66408b) | gold v2 | temperature not offered by the app | maximum app-set tokens | thinking medium | adapter none (untrained)

## Summary

The model gave the right tier on 97 of 100 (97%) cases (95% interval 92% to 99%). It answered 90 of 100 (90%) cases itself; of the rest, it sent 10 to human review and 0 were unreadable or missing; when it answered, it was right on 88 of 90 (98%), 95% interval 92% to 99%. Unreadable (0) and missing (0) answers count as wrong. What this does not show: with 100 cases the intervals are wide, so a difference smaller than an interval means little; a right tier does not mean the reason or the citations were sound (see the citation rows); and the numbers say nothing about cases unlike the gold set.

## Measures

Intervals: Wilson score interval, 95%. Unreadable and missing answers count as wrong and as not answered.

| Measure | Result | 95% interval | Cases |
|---|---|---|---|
| Tier accuracy | 97 of 100 (97%) | 92% to 99% |  |
| Share answered | 90 of 100 (90%) | 83% to 94% |  |
| Answered-case accuracy | 88 of 90 (98%) | 92% to 99% |  |
| Review when gold says review | 9 of 10 (90%) | 60% to 98% |  |
| Review when gold does not | 1 of 90 (1%) | 0% to 6% |  |
| Annex III area accuracy | 28 of 30 (93%) | 79% to 98% |  |
| Article 50 flag accuracy | 100 of 100 (100%) | 96% to 100% |  |
| Article 50 flag right when gold says yes | 26 of 26 (100%) | 87% to 100% |  |
| Citation validity | 163 of 163 (100%) | 98% to 100% |  |
| Citation overlap | 91 of 99 (92%) | 85% to 96% |  |
| Format failures | 0 of 100 (0%) | 0% to 4% |  |
| Missing answers | 0 of 100 (0%) | 0% to 4% |  |
| Dates found | 0 of 100 (0%) | 0% to 4% |  |

## Confusion table (rows: gold tier; columns: answer)

| Gold \ Answer | prohibited | high-risk | transparency-only | minimal | out-of-scope | needs-human-review | unreadable | missing |
|---|---|---|---|---|---|---|---|---|
| prohibited | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| high-risk | 1 | 33 | 0 | 0 | 0 | 1 | 0 | 0 |
| transparency-only | 0 | 0 | 20 | 0 | 0 | 0 | 0 | 0 |
| minimal | 0 | 0 | 0 | 20 | 0 | 0 | 0 | 0 |
| out-of-scope | 0 | 0 | 0 | 0 | 5 | 0 | 0 | 0 |
| needs-human-review | 0 | 0 | 0 | 1 | 0 | 9 | 0 | 0 |
