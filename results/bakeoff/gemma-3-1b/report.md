# Evaluation report: gemma-3-1b

Model build: 2d44e83dc9e80843d22fb941d3d699a0b1351aa6 | Prompt: v3 | Guideline: v3 | Gold set: v2 | Run date: 2026-12-27

## Summary

The model gave the right tier on 2 of 100 (2%) cases (95% interval 1% to 7%). It answered 16 of 100 (16%) cases itself; of the rest, it sent 0 to human review and 84 were unreadable or missing; when it answered, it was right on 2 of 16 (12%), 95% interval 3% to 36%. Unreadable (84) and missing (0) answers count as wrong. What this does not show: with 100 cases the intervals are wide, so a difference smaller than an interval means little; a right tier does not mean the reason or the citations were sound (see the citation rows); and the numbers say nothing about cases unlike the gold set.

## Measures

Intervals: Wilson score interval, 95%. Unreadable and missing answers count as wrong and as not answered.

| Measure | Result | 95% interval | Cases |
|---|---|---|---|
| Tier accuracy | 2 of 100 (2%) | 1% to 7% |  |
| Share answered | 16 of 100 (16%) | 10% to 24% |  |
| Answered-case accuracy | 2 of 16 (12%) | 3% to 36% |  |
| Review when gold says review | 0 of 10 (0%) | 0% to 28% |  |
| Review when gold does not | 0 of 90 (0%) | 0% to 4% |  |
| Annex III area accuracy | 1 of 30 (3%) | 1% to 17% |  |
| Article 50 flag accuracy | 4 of 100 (4%) | 2% to 10% |  |
| Article 50 flag right when gold says yes | 4 of 26 (15%) | 6% to 34% |  |
| Citation validity | 48 of 48 (100%) | 93% to 100% |  |
| Citation overlap | 5 of 99 (5%) | 2% to 11% |  |
| Format failures | 84 of 100 (84%) | 76% to 90% | GC-001, GC-003, GC-004, GC-005, GC-006, GC-007, GC-008, GC-009, GC-010, GC-013, GC-014, GC-015, GC-021, GC-022, GC-025, GC-026, GC-027, GC-028, GC-029, GC-030, GC-031, GC-032, GC-033, GC-034, GC-035, GC-036, GC-038, GC-039, GC-040, GC-041, GC-043, GC-044, GC-045, GC-046, GC-047, GC-048, GC-049, GC-050, GC-051, GC-052, GC-053, GC-054, GC-055, GC-056, GC-057, GC-059, GC-060, GC-062, GC-063, GC-064, GC-066, GC-067, GC-068, GC-069, GC-070, GC-071, GC-073, GC-074, GC-075, GC-076, GC-077, GC-078, GC-079, GC-080, GC-081, GC-082, GC-083, GC-084, GC-085, GC-086, GC-087, GC-088, GC-089, GC-090, GC-091, GC-092, GC-093, GC-094, GC-095, GC-096, GC-097, GC-098, GC-100, GC-101 |
| Missing answers | 0 of 100 (0%) | 0% to 4% |  |
| Dates found | 0 of 100 (0%) | 0% to 4% |  |

## Confusion table (rows: gold tier; columns: answer)

| Gold \ Answer | prohibited | high-risk | transparency-only | minimal | out-of-scope | needs-human-review | unreadable | missing |
|---|---|---|---|---|---|---|---|---|
| prohibited | 0 | 3 | 0 | 0 | 0 | 0 | 7 | 0 |
| high-risk | 0 | 2 | 0 | 0 | 0 | 0 | 33 | 0 |
| transparency-only | 0 | 3 | 0 | 0 | 0 | 0 | 17 | 0 |
| minimal | 0 | 3 | 0 | 0 | 0 | 0 | 17 | 0 |
| out-of-scope | 0 | 1 | 0 | 0 | 0 | 0 | 4 | 0 |
| needs-human-review | 0 | 4 | 0 | 0 | 0 | 0 | 6 | 0 |
