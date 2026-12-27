# AI Act Lab — Cross-Cutting Spec (Slice 2)

**Date:** 2026-12-27
**Status:** approved by the owner, 2026-12-27
**Scope:** conventions added for slice 2, "train and measure". Requirements: `requirements/requirements-002.md`; tests: `test-cases/test-cases-002.md`. Slice 1's `specs/cross-cutting.md` still holds in full (plain scripts, Python 3.13, pinned versions, the answer record, the confidentiality guard, the model supply chain, thinking off, fail loudly, determinism); this document adds to it and changes nothing in it.

*The shared rules for slice 2: how training runs, where adapters live, the shape of a training example and a training line, the run record, and the new files.*

## Expert Panel

| Expert | Work | Role in This Document |
|---|---|---|
| George Fairbanks | *Just Enough Software Architecture* | Risk first: the 5,000-token training line is tested before anything depends on it |
| Michael Keeling | *Design It!* | Decisions recorded as ADRs, numbered after slice 1's |
| Andrew Hunt & David Thomas | *The Pragmatic Programmer* | One source of truth: training lines built from the exam prompt, never copied |
| Martin Kleppmann | *Designing Data-Intensive Applications* | One-way data flow; derived files rebuilt, not hand-edited |
| Luciano Ramalho | *Fluent Python* (2nd ed.) | Plain dataclasses, standard library first |
| Edward J. Hu et al.; Tim Dettmers et al. | *LoRA*; *QLoRA* | Record rank, scale and layers for every run; 4-bit base with LoRA |
| Sebastian Raschka | *Practical Tips for Finetuning LLMs Using LoRA* | Scale about twice the rank; change one setting at a time |
| Yu-Ang Lee et al. | *Learning Rate Matters* | Learning rate is the setting swept first |

## Architecturally Significant Requirements

- **R2-TD-7 with R2-TR-1 (exam instructions in every training line, within 6.5 GB).** The exam prompt is about 4,550 tokens (counted with the model's tokenizer, 2026-12-27), so a training line is about 5,000 tokens. The October practice run, with much shorter lines, peaked at 6.4 GB with 8 layers. This is the slice's largest risk: it is measured first (P5-C01) and has a fallback decided in advance (ADR-012).
- **R2-TD-7 (trained equals measured).** The tokens the model sees in training must be the tokens it sees in the exam, including the chat template with thinking off. A mismatch would train one task and measure another (ADR-011).
- **R2-TR-5, R2-TS-5 (each saved copy scored under exam conditions).** Scoring reuses slice 1's runner and evaluation with an adapter added, never a second scoring path.
- **R2-TR-8, R2-TS-4 (test set sealed).** Enforced in code, not by good intentions (domain spec ADR-018).

## ADR-010: Training settings (owner's decisions)

**Context.** The owner chooses the training settings (house rule). Slice 2 allows at most four counted runs (R2-TR-3), the first three differing only in learning rate.
**Decision (owner, 2026-12-27, D-S2-17 to D-S2-19).**

| Setting | Value | Note |
|---|---|---|
| Method | LoRA on the 4-bit Qwen3.5-0.8B at the pinned revision | `fine-tune-type lora` |
| Rank, scale | 8, 20 | As in the practice run |
| Layers trained | 8 to start; set by the memory test (ADR-012) | |
| Learning rates, runs 1 to 3 | 5e-5, 1e-4, 2e-4 | Run 4: one change, chosen after runs 1 to 3 |
| Steps | 900 (2 epochs of 450 at batch size 1) | |
| Saved copies | every 300 steps: 300, 600, 900 | R2-TR-5 |
| Batch size | 1, with gradient checkpointing | Practice run: larger batches ran out of memory |
| Prompt masking | on: loss only on the answer record | The model learns to answer, not to repeat the prompt |
| Validation | every 50 steps on the 50 validation examples | Watched, never used to decide (R2-TR-5) |
| Training seed | 2612, recorded per run | |
| Maximum sequence length | the longest training line plus 64 tokens, measured at freeze | No line may be truncated (ADR-011) |

**Consequences.** Every setting is written to the run record (R2-TR-4). A change to any setting other than the learning rate in runs 1 to 3 is refused by `lab.train`.

## ADR-011: Training lines match the exam exactly

**Context.** R2-TD-7. The runner renders the exam prompt through the model's chat template with thinking off (slice 1 ADR-009). `mlx-lm` can apply a chat template itself, but may render it differently (for example, the empty thinking block that thinking-off adds).
**Options.** (1) Chat-format lines, letting `mlx-lm` apply the template; (2) prompt-and-completion lines, the prompt pre-rendered by the same call the runner uses; (3) plain-text lines, fully pre-rendered, without prompt masking.
**Decision.** The contract, not the mechanism: the token sequence of a training line's prompt part must equal, token for token, what the runner feeds the model for the same case, and the answer part is the record's JSON followed by the end-of-turn token. P5-C01 tests options 2 then 1 against this contract and records which one holds; option 3 is used only if neither does, and loses prompt masking (recorded as a change).
**Consequences.** A test builds one training line and one runner prompt for the same case and compares their tokens. Training lines are derived files, rebuilt from the frozen training set and the exam prompt, and never committed (they would repeat the 17 KB prompt 500 times).

## ADR-012: Memory limit and the fallback

**Context.** R2-TR-1, R2-TR-2; the owner's decision on what to do if lines do not fit (D-S2-20).
**Decision.** `lab.train` runs `mlx-lm` as a child process and reads its report lines, which include peak memory. If a reported peak exceeds 6.5 GB, it stops the child and records the run as stopped for memory. The memory test runs 10 steps on the 10 longest training lines with the planned settings. If it fails: (1) retry with 8 layers, then 4; (2) if 4 layers still fail, stop and bring the owner a shorter exam prompt to approve, used for both training and the exam, with the untrained model re-scored on it so before and after stay comparable. Each change and its reason go in the notebook.
**Consequences.** The full prompt is kept unless memory makes it impossible, and a shorter prompt never enters by the back door.

## ADR-013: Adapters live outside git

**Decision.** Saved copies go to `adapters/run-{NNN}/` in the working folder (already git-ignored), one sub-folder per saved step. Each copy's weights file is hashed (sha256) and the hash recorded in the run record; scoring and the final report name the hash, so the result is tied to exact weights without committing them.
**Consequences.** Deleting the working folder loses the adapters but not the evidence; a lost adapter means re-training, not a changed result.

## File formats (additions)

| Data | Format and place | Committed |
|---|---|---|
| Near-copy settings | TOML, `data/train/near-copy.toml` (method, threshold, fixed before batch 1) | yes |
| Sector keywords | TOML, `data/train/sectors.toml` | yes |
| Training batches | JSON Lines, `data/train/batches/batch-{NN}.jsonl` | yes |
| Batch reports | Markdown, `data/train/batches/batch-{NN}.report.md` | yes |
| Spot-check records | CSV + JSON, `data/train/spotcheck/batch-{NN}.csv`, `.json` (seed, sampled ids, verdicts, rewrite, owner decision) | yes |
| Frozen training set | JSON Lines + meta, `data/train/train-v{N}.jsonl`, `train-v{N}.meta.json` (version, sha256, split seed, counts, prompt sha256) | yes |
| Training lines | JSON Lines, `work/train-v{N}/train.jsonl`, `valid.jsonl` | no (derived) |
| Leakage and sector reports | Markdown, `results/training/leakage-*.md`, `results/training/sectors.md` | yes |
| Selection rule | Markdown, `docs/training/selection-rule.md`, committed before run 1's first score | yes |
| Run record | JSON, `results/training/run-{NNN}/run.json` | yes |
| Loss log | CSV, `results/training/run-{NNN}/loss.csv` | yes |
| Scored copy | `results/training/run-{NNN}/step-{SSSS}/` with slice 1's `outputs.jsonl`, `run.json`, `metrics.json`, `report.md` | yes |
| Copy table and choice | Markdown, `results/training/selection.md` | yes |
| Test set | JSON Lines + meta, `data/test/test-v{N}.jsonl`, `.meta.json`; review sheets `data/test/review/batch-{NN}.csv` | yes |
| Test-set use record | JSON Lines, `data/test/use-record.jsonl` | yes |
| Final result | `results/final/` with one scored folder per model and `report.md` | yes |
| Adapters | `adapters/run-{NNN}/step-{SSSS}/` | never |
| Notebook | Markdown, `notebook/{date}-{NN}.md`, one per run and one for the memory test | yes |

## Shared contracts

**Training example** (one line of a batch file): `id` (`TD-0001`…), `description` (60 to 200 words), `record` (the answer record from slice 1, unchanged), `group` (one of the seven GS-1 groups), `tags` (slice 1's vocabulary plus `planted-instruction`), `sector` (from `sectors.toml`), `batch` (1 to 5), `written_by` (`claude`), `never_train` (always `false`; the field exists so a gold or test case can never pass as an example).

```json
{"id": "TD-0042", "description": "A regional lender uses a model that ...", "group": "high-risk-annex-iii",
 "record": {"tier": "high-risk", "route": "annex-iii", "annex_iii_area": 5, "annex_iii_point": "5(b)", "annex_i_legislation": null,
            "art50_flag": false, "articles": ["Art. 6(2)", "Annex III 5(b)"], "review_reason": null,
            "reason": "The system scores the creditworthiness of individuals, an Annex III use."},
 "tags": ["area-5", "boundary"], "sector": "finance", "batch": 1, "written_by": "claude", "never_train": false}
```

**Run record** (`results/training/run-{NNN}/run.json`), the fields R2-TR-4 requires plus status: `run` (`001`…), `counted` (true once a copy is scored), `status` (`running`, `complete`, `stopped-memory`, `stopped-owner`, `crashed`), `stop_reason`, `repeat_of` (a run number or null), `base_model`, `base_revision`, `training_set` (version and sha256), `prompt_sha256`, `settings` (method, rank, scale, layers, learning rate, steps, batch size, seed, maximum sequence length, prompt masking, gradient checkpointing), `peak_memory_gb`, `minutes`, `copies` (list of `{step, adapter_sha256, scored}`), `mlx_lm_version`, `started`, `run_by` (`owner`).

## Determinism

- Split seed 2611; training seed 2612; spot-check seed per batch, recorded. Scoring is slice 1's: greedy, 400 tokens, thinking off.
- Training on Apple GPUs is not guaranteed bit-identical between runs; repeatability is therefore claimed for scoring (a saved copy answers the same way every time), not for training itself. This is stated in the final report.

## Repository layout (additions)

```
lab/examples.py   training examples: checks, mix, sectors, near-copy, spot-check, freeze
lab/train.py      memory test, training runs, run records, scoring of saved copies
lab/select.py     the adapter selection rule and the copy table
lab/testset.py    test-set build, sealing and use record (reuses lab.gold checks)
lab/final.py      the final before-and-after report and verdicts
data/train/       near-copy and sector settings, batches, spot-checks, frozen set
data/test/        test set, review sheets, use record
results/training/ run records, loss logs, scored copies, selection, leakage and sector reports
results/final/    the final test
adapters/         saved copies, git-ignored
work/             derived training lines, git-ignored
```

`work/` is added to `.gitignore` in P5-C01.

## Owner-facing conventions

Unchanged from slice 1: one line per command, given exactly, with what appears on screen and how long it takes (R2-LG-1). New: before each run the owner records a prediction (R2-LG-2), and a guide to reading a run comes before the first one (R2-LG-4).

## Changelog

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-27 | First version | Slice 2 requirements and test cases approved | owner/AI |

---

*Developed using the Grounded Vibe Methodology*
