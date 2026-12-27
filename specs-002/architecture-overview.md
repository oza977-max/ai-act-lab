# AI Act Lab — Architecture Overview (Slice 2)

**Date:** 2026-12-27
**Status:** approved by the owner, 2026-12-27
**Scope:** how slice 2 fits together. Details: `specs-002/cross-cutting.md`, `specs-002/training-and-measurement.md`. Slice 1: `specs/architecture-overview.md`.

*One page: what slice 2 adds to the lab, how the parts connect, and why it still feels like one system.*

## Expert Panel

| Expert | Work | Role in This Document |
|---|---|---|
| Simon Brown | *Software Architecture for Developers* | Context and containers in plain words |
| Frederick Brooks | *The Mythical Man-Month* | Conceptual integrity check |
| George Fairbanks | *Just Enough Software Architecture* | Where the risk sits |

## System context

One person, one laptop, no network service. The owner runs commands; Claude writes examples and test drafts in the chat and builds the tools. The model, Qwen3.5-0.8B, runs on the Mac through `mlx-lm`. Nothing leaves the machine except commits to the public repository, which the confidentiality guard checks.

## Containers

| Part | What it does | New or reused |
|---|---|---|
| Examples (`lab.examples`) | Checks, filters, spot-checks and freezes the 500 training examples | New |
| Trainer (`lab.train`) | Memory test, training runs, run records, scoring of saved copies | New |
| Runner (`lab.bakeoff`) | Answers exam cases, now optionally with an adapter or on the sealed test set | Reused, extended |
| Evaluation (`lab.evaluate`, `lab.stats`, `lab.records`, `lab.articles`) | Scores answers with intervals | Reused; sealed-file refusal and a citation command added |
| Selector (`lab.select`) | Applies the fixed rule to the table of scored copies | New |
| Test set (`lab.testset`) | Builds and seals the 100 fresh cases, keeps the use record | New, on slice 1's gold checks |
| Final report (`lab.final`) | Before and after, verdicts, evidence | New |
| End-to-end check (`lab.closure`) | Rebuilds and re-runs everything from a fresh copy | Reused, extended to slice 2 |

The flow, in one line: examples → frozen training set → runs → scored copies → selection → (sealed test set) → final scoring → final report.

## Key decisions

- Training lines match the exam token for token (cross-cutting ADR-011), tested before any run.
- Memory is measured first, with a fallback fixed in advance (ADR-012).
- Every scoring goes through slice 1's runner and evaluation (ADR-020).
- The test set is sealed in code and every use is logged (ADR-018).
- The adapter is chosen by a rule committed before any score (ADR-019).
- Verdicts come from one function tested against its own numbers (ADR-022).

## Quality attributes

| Attribute | How it is met |
|---|---|
| Fits in 8 GB | Batch size 1, gradient checkpointing, 8 or fewer layers, a 6.5 GB stop |
| Honest result | Sealed test set, fixed selection rule, verdicts with intervals, limits stated |
| Repeatable | Fixed seeds; scoring repeatable; training's non-bit-identity stated |
| Confidential | Same guard; every case fictional; checks print IDs, not other sets' text |
| Teachable | Owner runs every run with a prediction first; a learning entry per chunk |

## Conceptual integrity

Slice 2 adds tools beside slice 1's and extends two of them (runner, evaluation) at narrow seams, so every number in the project, bake-off, development or final, is produced by the same code under the same conditions. The answer record, the article table and the statistics are not redefined. One risk to integrity is noted: the test set reuses the gold checks with a different id prefix; a test confirms both use the same rules.

## Changelog

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-27 | First version | Slice 2 specs | owner/AI |

---

*Developed using the Grounded Vibe Methodology*
