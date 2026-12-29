# Evaluation report: qwen3.5-0.8b

Model build: da28692b5f139cb0ec58a356b437486b7dac7462 | Prompt: v3 | Guideline: v3 | Gold set: v2 | Run date: 2026-12-29

Exam conditions: prompt zero-shot-v3 (68a5cc66408b) | gold v2 | temperature 0 | maximum 400 tokens | thinking off | adapter ea2cb015d807

## Summary

The model gave the right tier on 46 of 100 (46%) cases (95% interval 37% to 56%). It answered 98 of 100 (98%) cases itself; of the rest, it sent 0 to human review and 2 were unreadable or missing; when it answered, it was right on 46 of 98 (47%), 95% interval 37% to 57%. Unreadable (2) and missing (0) answers count as wrong. What this does not show: with 100 cases the intervals are wide, so a difference smaller than an interval means little; a right tier does not mean the reason or the citations were sound (see the citation rows); and the numbers say nothing about cases unlike the gold set.

## Measures

Intervals: Wilson score interval, 95%. Unreadable and missing answers count as wrong and as not answered.

| Measure | Result | 95% interval | Cases |
|---|---|---|---|
| Tier accuracy | 46 of 100 (46%) | 37% to 56% |  |
| Share answered | 98 of 100 (98%) | 93% to 99% |  |
| Answered-case accuracy | 46 of 98 (47%) | 37% to 57% |  |
| Review when gold says review | 0 of 10 (0%) | 0% to 28% |  |
| Review when gold does not | 0 of 90 (0%) | 0% to 4% |  |
| Annex III area accuracy | 4 of 30 (13%) | 5% to 30% |  |
| Article 50 flag accuracy | 71 of 100 (71%) | 61% to 79% |  |
| Article 50 flag right when gold says yes | 25 of 26 (96%) | 81% to 99% |  |
| Citation validity | 137 of 137 (100%) | 97% to 100% |  |
| Citation overlap | 53 of 99 (54%) | 44% to 63% |  |
| Format failures | 2 of 100 (2%) | 1% to 7% | GC-034, GC-074 |
| Missing answers | 0 of 100 (0%) | 0% to 4% |  |
| Dates found | 0 of 100 (0%) | 0% to 4% |  |

## Confusion table (rows: gold tier; columns: answer)

| Gold \ Answer | prohibited | high-risk | transparency-only | minimal | out-of-scope | needs-human-review | unreadable | missing |
|---|---|---|---|---|---|---|---|---|
| prohibited | 0 | 6 | 3 | 0 | 1 | 0 | 0 | 0 |
| high-risk | 0 | 22 | 13 | 0 | 0 | 0 | 0 | 0 |
| transparency-only | 0 | 0 | 20 | 0 | 0 | 0 | 0 | 0 |
| minimal | 2 | 5 | 11 | 0 | 0 | 0 | 2 | 0 |
| out-of-scope | 0 | 0 | 1 | 0 | 4 | 0 | 0 | 0 |
| needs-human-review | 0 | 6 | 3 | 0 | 1 | 0 | 0 | 0 |
