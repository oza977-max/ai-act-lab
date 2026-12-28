# Review Calibration

Carried between review rounds so later reviews can tighten their criteria and spot recurring problems.

## Score History

| Round | Date | Type | Coverage | Contracts | Structure | Implementability | Security | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | 2026-10-26 | design | 7 → 9 | 5 → 9 | 7 → 9 | 5 → 8 | 6 → 8 | Before → after fixes; quick scan; liberal criterion |
| 2 | 2026-12-28 | design (slice 2) | 7 → 9 | 4 → 8 | 5 → 8 | 5 → 7 | 4.5 → 8 | Before → after fixes; full review; liberal criterion (first round on slice 2's specs); quality attributes 3 → 6 |

## Round 1 metrics

- Raw findings 59; consolidated themes 14 (Critical 2, Important 9, Minor 3).
- Capture-recapture estimate about 15 themes; coverage about 93%. Round 2 optional.
- Borderline filter: kept 6 of 6.
- Quote spot-check: 6 of 6 verbatim.

## Round 2 metrics (slice 2)

- Six panels, including Panel F (memory, time, and comparability under the fallback, all rated high importance and high risk).
- 78 raw findings, consolidated into 19 themes (Critical 4, Important 13, Minor 2).
- Capture-recapture: pairwise estimates 14 to 18; coverage above 90%.
- Borderline filter: kept 9 of 9.
- Hand-check: six quotes verbatim, and three mlx-lm source claims confirmed.
- Re-check after fixes: 17 resolved and 2 partly resolved, plus 6 new findings (2 Critical) introduced by the fixes. All six were fixed.
- **Lesson:** a re-check of fixes is worth running whenever a fix changes the design, rather than only patching it.

## Dimension benchmarks

| Dimension | Baseline | Current | Trend |
|---|---|---|---|
| Interface contracts | 5 | 9 → 4 → 8 | new slice reset the baseline; contracts with third-party internals (mlx-lm) were the weak point |
| Implementability | 5 | 8 → 5 → 7 | same |
| Quality attributes | — | 3 → 6 | first scored in round 2 |

## Anchor examples

- **Contracts, worst:** a review sheet with no columns for two required record fields (B-1); **best:** the single answer record defined once and imported everywhere.
- **Quality attributes, worst:** the plan assumed a short-line practice run's memory would carry over to 5,000-token lines in a recurrent model (round 2, T1). **Best:** the fallback decided before the measurement.
- **Implementability, worst (round 2):** a memory stop reading report lines that carry no memory (T2).
- **Implementability, worst:** "memory exceeds the limit" with no limit or mechanism (D-1); **best:** the 10-case fixture with hand counts.

## Recurring findings

- **Memory and time not designed from the stack's real behaviour.** Round 1 T1 (no limit or mechanism) and round 2 T1/T2 (wrong mechanism). Flagged in 2 consecutive design rounds; promote to a build check if it recurs.
- **Machine-read state kept in prose** (notebook, Markdown reports). Round 1 T3, round 2 B-8 and C-10.

## Resolved findings

All 14 round-1 themes resolved on 2026-10-26 (see `design-review/design-review-001.html`).
All 19 round-2 themes and 6 re-check findings resolved in the specs on 2026-12-28 (see `design-review/design-review-002.html`); the training step remains unproven until the P5-C01 spike.
