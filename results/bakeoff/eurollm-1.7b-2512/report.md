# Evaluation report: eurollm-1.7b-2512

Model build: e8faa77eb3c5e3a24e7de936cac9debd591e52f4 | Prompt: v3 | Guideline: v3 | Gold set: v2 | Run date: 2026-12-27

## Summary

The model gave the right tier on 0 of 100 (0%) cases (95% interval 0% to 4%). It answered 0 of 100 (0%) cases itself; of the rest, it sent 0 to human review and 100 were unreadable or missing; it answered no case itself, so its accuracy when answering is not defined. Unreadable (100) and missing (0) answers count as wrong. What this does not show: with 100 cases the intervals are wide, so a difference smaller than an interval means little; a right tier does not mean the reason or the citations were sound (see the citation rows); and the numbers say nothing about cases unlike the gold set.

## Measures

Intervals: Wilson score interval, 95%. Unreadable and missing answers count as wrong and as not answered.

| Measure | Result | 95% interval | Cases |
|---|---|---|---|
| Tier accuracy | 0 of 100 (0%) | 0% to 4% |  |
| Share answered | 0 of 100 (0%) | 0% to 4% |  |
| Answered-case accuracy | not defined (0 cases) | not defined |  |
| Review when gold says review | 0 of 10 (0%) | 0% to 28% |  |
| Review when gold does not | 0 of 90 (0%) | 0% to 4% |  |
| Annex III area accuracy | 0 of 30 (0%) | 0% to 11% |  |
| Article 50 flag accuracy | 0 of 100 (0%) | 0% to 4% |  |
| Article 50 flag right when gold says yes | 0 of 26 (0%) | 0% to 13% |  |
| Citation validity | not defined (0 cases) | not defined |  |
| Citation overlap | 0 of 99 (0%) | 0% to 4% |  |
| Format failures | 100 of 100 (100%) | 96% to 100% | GC-001, GC-002, GC-003, GC-004, GC-005, GC-006, GC-007, GC-008, GC-009, GC-010, GC-011, GC-012, GC-013, GC-014, GC-015, GC-016, GC-017, GC-018, GC-019, GC-020, GC-021, GC-022, GC-023, GC-025, GC-026, GC-027, GC-028, GC-029, GC-030, GC-031, GC-032, GC-033, GC-034, GC-035, GC-036, GC-037, GC-038, GC-039, GC-040, GC-041, GC-042, GC-043, GC-044, GC-045, GC-046, GC-047, GC-048, GC-049, GC-050, GC-051, GC-052, GC-053, GC-054, GC-055, GC-056, GC-057, GC-058, GC-059, GC-060, GC-061, GC-062, GC-063, GC-064, GC-065, GC-066, GC-067, GC-068, GC-069, GC-070, GC-071, GC-072, GC-073, GC-074, GC-075, GC-076, GC-077, GC-078, GC-079, GC-080, GC-081, GC-082, GC-083, GC-084, GC-085, GC-086, GC-087, GC-088, GC-089, GC-090, GC-091, GC-092, GC-093, GC-094, GC-095, GC-096, GC-097, GC-098, GC-099, GC-100, GC-101 |
| Missing answers | 0 of 100 (0%) | 0% to 4% |  |
| Dates found | 0 of 100 (0%) | 0% to 4% |  |

## Confusion table (rows: gold tier; columns: answer)

| Gold \ Answer | prohibited | high-risk | transparency-only | minimal | out-of-scope | needs-human-review | unreadable | missing |
|---|---|---|---|---|---|---|---|---|
| prohibited | 0 | 0 | 0 | 0 | 0 | 0 | 10 | 0 |
| high-risk | 0 | 0 | 0 | 0 | 0 | 0 | 35 | 0 |
| transparency-only | 0 | 0 | 0 | 0 | 0 | 0 | 20 | 0 |
| minimal | 0 | 0 | 0 | 0 | 0 | 0 | 20 | 0 |
| out-of-scope | 0 | 0 | 0 | 0 | 0 | 0 | 5 | 0 |
| needs-human-review | 0 | 0 | 0 | 0 | 0 | 0 | 10 | 0 |
