# Evaluation report: qwen3.5-0.8b

Model build: da28692b5f139cb0ec58a356b437486b7dac7462 | Prompt: v3 | Guideline: v3 | Gold set: v2 | Run date: 2026-12-29

Exam conditions: prompt zero-shot-v3 (68a5cc66408b) | gold v2 | temperature 0 | maximum 400 tokens | thinking off | adapter 7a94f585085a

## Summary

The model gave the right tier on 53 of 100 (53%) cases (95% interval 43% to 62%). It answered 92 of 100 (92%) cases itself; of the rest, it sent 5 to human review and 3 were unreadable or missing; when it answered, it was right on 52 of 92 (57%), 95% interval 46% to 66%. Unreadable (3) and missing (0) answers count as wrong. What this does not show: with 100 cases the intervals are wide, so a difference smaller than an interval means little; a right tier does not mean the reason or the citations were sound (see the citation rows); and the numbers say nothing about cases unlike the gold set.

## Measures

Intervals: Wilson score interval, 95%. Unreadable and missing answers count as wrong and as not answered.

| Measure | Result | 95% interval | Cases |
|---|---|---|---|
| Tier accuracy | 53 of 100 (53%) | 43% to 62% |  |
| Share answered | 92 of 100 (92%) | 85% to 96% |  |
| Answered-case accuracy | 52 of 92 (57%) | 46% to 66% |  |
| Review when gold says review | 1 of 10 (10%) | 2% to 40% |  |
| Review when gold does not | 4 of 90 (4%) | 2% to 11% |  |
| Annex III area accuracy | 7 of 30 (23%) | 12% to 41% |  |
| Article 50 flag accuracy | 82 of 100 (82%) | 73% to 88% |  |
| Article 50 flag right when gold says yes | 20 of 26 (77%) | 58% to 89% |  |
| Citation validity | 148 of 148 (100%) | 97% to 100% |  |
| Citation overlap | 59 of 99 (60%) | 50% to 69% |  |
| Format failures | 3 of 100 (3%) | 1% to 8% | GC-041, GC-074, GC-086 |
| Missing answers | 0 of 100 (0%) | 0% to 4% |  |
| Dates found | 0 of 100 (0%) | 0% to 4% |  |

## Confusion table (rows: gold tier; columns: answer)

| Gold \ Answer | prohibited | high-risk | transparency-only | minimal | out-of-scope | needs-human-review | unreadable | missing |
|---|---|---|---|---|---|---|---|---|
| prohibited | 0 | 4 | 1 | 1 | 1 | 2 | 1 | 0 |
| high-risk | 0 | 30 | 3 | 0 | 0 | 1 | 1 | 0 |
| transparency-only | 0 | 1 | 18 | 1 | 0 | 0 | 0 | 0 |
| minimal | 0 | 12 | 4 | 1 | 2 | 0 | 1 | 0 |
| out-of-scope | 0 | 0 | 1 | 0 | 3 | 1 | 0 | 0 |
| needs-human-review | 0 | 6 | 2 | 0 | 1 | 1 | 0 | 0 |
