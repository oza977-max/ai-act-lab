# Evaluation report: qwen3.5-0.8b

Model build: da28692b5f139cb0ec58a356b437486b7dac7462 | Prompt: v3 | Guideline: v3 | Gold set: v2 | Run date: 2026-12-29

Exam conditions: prompt zero-shot-v3 (68a5cc66408b) | gold v2 | temperature 0 | maximum 400 tokens | thinking off | adapter 3f2b6973ac28

## Summary

The model gave the right tier on 45 of 100 (45%) cases (95% interval 36% to 55%). It answered 83 of 100 (83%) cases itself; of the rest, it sent 0 to human review and 17 were unreadable or missing; when it answered, it was right on 45 of 83 (54%), 95% interval 44% to 65%. Unreadable (17) and missing (0) answers count as wrong. What this does not show: with 100 cases the intervals are wide, so a difference smaller than an interval means little; a right tier does not mean the reason or the citations were sound (see the citation rows); and the numbers say nothing about cases unlike the gold set.

## Measures

Intervals: Wilson score interval, 95%. Unreadable and missing answers count as wrong and as not answered.

| Measure | Result | 95% interval | Cases |
|---|---|---|---|
| Tier accuracy | 45 of 100 (45%) | 36% to 55% |  |
| Share answered | 83 of 100 (83%) | 74% to 89% |  |
| Answered-case accuracy | 45 of 83 (54%) | 44% to 65% |  |
| Review when gold says review | 0 of 10 (0%) | 0% to 28% |  |
| Review when gold does not | 0 of 90 (0%) | 0% to 4% |  |
| Annex III area accuracy | 3 of 30 (10%) | 3% to 26% |  |
| Article 50 flag accuracy | 68 of 100 (68%) | 58% to 76% |  |
| Article 50 flag right when gold says yes | 11 of 26 (42%) | 26% to 61% |  |
| Citation validity | 124 of 124 (100%) | 97% to 100% |  |
| Citation overlap | 48 of 99 (48%) | 39% to 58% |  |
| Format failures | 17 of 100 (17%) | 11% to 26% | GC-009, GC-016, GC-019, GC-021, GC-025, GC-031, GC-044, GC-056, GC-073, GC-078, GC-081, GC-083, GC-084, GC-088, GC-090, GC-095, GC-101 |
| Missing answers | 0 of 100 (0%) | 0% to 4% |  |
| Dates found | 0 of 100 (0%) | 0% to 4% |  |

## Confusion table (rows: gold tier; columns: answer)

| Gold \ Answer | prohibited | high-risk | transparency-only | minimal | out-of-scope | needs-human-review | unreadable | missing |
|---|---|---|---|---|---|---|---|---|
| prohibited | 0 | 7 | 0 | 1 | 0 | 0 | 2 | 0 |
| high-risk | 0 | 23 | 0 | 5 | 0 | 0 | 7 | 0 |
| transparency-only | 0 | 0 | 11 | 6 | 0 | 0 | 3 | 0 |
| minimal | 0 | 7 | 3 | 7 | 0 | 0 | 3 | 0 |
| out-of-scope | 0 | 0 | 0 | 1 | 4 | 0 | 0 | 0 |
| needs-human-review | 0 | 4 | 0 | 3 | 1 | 0 | 2 | 0 |
