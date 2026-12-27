# AI Act Lab — Requirements Health Report (Slice 2)

**Date:** 2026-12-27
**Scope:** `requirements/requirements-002.md`, 41 requirements (38 in scope, R2-WN-1 to R2-WN-3 Won't)

*Before writing tests, every requirement is checked for four defects: untestable wording, contradictions, design decisions in disguise, and gaps. Six issues were found. None blocks test writing, but two would make a test impossible to pass or fail cleanly.*

## Summary

| Check | Result |
|---|---|
| Untestable or ambiguous requirements | 1 (H2-5) |
| Inconsistencies | 2 (H2-1, H2-2) |
| Weak requirements (duplicates, wrong order) | 1 (H2-6) |
| Missing coverage | 2 (H2-3, H2-4) |
| Training-mix arithmetic (R2-TD-2 minimums fit inside 500) | passes: the minimums add up to about 255 |
| Every in-scope requirement traces to a deliverable | passes |

## Issues

### H2-1. The third G-1 condition has no clear measure or verdict (R2-ME-2, inconsistency)

R2-ME-2 asks for "a gain over the untrained model whose 95% interval excludes zero", but does not say a gain in what. It also applies the "met, not proven" verdict to every condition. For this one, the interval *is* the test, so "met, not proven" can never occur. Recommendation: the gain is slice 1's paired difference in tier accuracy (EV-7), and its verdict is only "met" or "not met".

### H2-2. "Not read in any way" clashes with drafting and checking the test set (R2-TR-8 with R2-TS-2 and R2-TS-3, inconsistency)

R2-TR-8 says the test set shall not be read or used in any way during the training runs. But the test cases may be drafted and judged while the runs happen, and the near-copy check must read them. Taken literally, no test could pass. Recommendation: the test set may be drafted, judged and checked for near-copies during the runs. It shall not be scored by any model, nor used to choose a setting or an adapter, before the final test.

### H2-3. Does a crashed or stopped run count towards the limit of 4? (R2-TR-3, gap)

A run can fail: out of memory, a crash, or stopped by the owner because the loss looks wrong (R2-LG-4 teaches when to stop). The requirement does not say whether that run uses up one of the 4. Recommendation: a run that ends with no scored copy is recorded in the notebook but does not count; it may be repeated once with the same settings. A run with at least one scored copy counts.

### H2-4. A batch that fails its check twice (R2-TD-10, gap)

If a rewritten batch also has 2 or more wrong labels in 10, the requirement loops without end. Recommendation: after a second failed check, Claude stops writing and the owner decides what to do (for example, a guideline change or a narrower batch).

### H2-5. "The seven labels" is ambiguous (R2-TD-2, ambiguous)

The guideline has six tier labels. The gold set counts seven groups because high-risk splits into Annex III and Annex I routes (GS-1). Recommendation: name the seven groups as in GS-1: prohibited, high-risk through Annex III, high-risk through Annex I, transparency-only, minimal, needs-human-review, out-of-scope.

### H2-6. The test-set half of the near-copy check cannot run when R2-TD-8 is checked (R2-TD-8, wrong order)

R2-TD-8 compares training examples with test cases, but test cases are only written after the training set is frozen (R2-TS-2). R2-TS-3 already runs that comparison once the test set exists. Recommendation: R2-TD-8 checks against the gold set only, and points to R2-TS-3 for the test set.

---

*Developed using the Grounded Vibe Methodology*
