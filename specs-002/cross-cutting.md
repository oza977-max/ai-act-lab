# AI Act Lab — Cross-Cutting Spec (Slice 2)

**Date:** 2026-12-27
**Status:** approved by the owner, 2026-12-27; revised after design review 002 (owner triage 2026-12-28)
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

- **R2-TD-7 with R2-TR-1 (exam instructions in every training line, within 6.5 GB).** The exam prompt is about 4,550 tokens (counted with the model's tokenizer, 2026-12-27), so a training line is about 5,000 tokens. The October practice run, with much shorter lines, peaked at 6.4 GB with 8 layers. This is the slice's largest risk. Design review 002 showed the stock trainer cannot meet it: 18 of the model's 24 layers are recurrent and, in training mode, run token by token and keep a large state per token (about 5 GB for one trained layer at 5,000 tokens), and the output layer adds about 2.5 GB. The answer is a training step of our own (ADR-023), proved by a spike in P5-C01 before anything depends on it.
- **R2-TD-7 (trained equals measured).** The tokens the model sees in training must be the tokens it sees in the exam, including the chat template with thinking off. A mismatch would train one task and measure another (ADR-024).
- **R2-TR-5, R2-TS-5 (each saved copy scored under exam conditions).** Scoring reuses slice 1's runner and evaluation with an adapter added, never a second scoring path.
- **R2-TR-8, R2-TS-4 (test set sealed).** Enforced in code, not by good intentions (domain spec ADR-018).

## ADR-010: Training settings (owner's decisions)

**Context.** The owner chooses the training settings (house rule). Slice 2 allows at most four counted runs (R2-TR-3), the first three differing only in learning rate.
**Decision (owner, 2026-12-27, D-S2-17 to D-S2-19).**

| Setting | Value | Note |
|---|---|---|
| Method | LoRA on the 4-bit Qwen3.5-0.8B at the pinned revision | `fine-tune-type lora` |
| Rank, scale | 8, 20 | As in the practice run |
| Layers trained | 6 to start (owner D-S2-22, after the P5-C01 spike); set by the memory test (ADR-023) | Spike: 8 layers stopped at 6.53 GB; 6 layers 5.31 GB; 4 layers 4.45 GB |
| Learning rates, runs 1 to 3 | 5e-5, 1e-4, 2e-4 | Run 4: one change, chosen after runs 1 to 3 |
| Steps | 900 (2 epochs of 450 at batch size 1) | |
| Saved copies | every 300 steps: 300, 600, 900 | R2-TR-5 |
| Batch size | 1 | Practice run: larger batches ran out of memory. Gradient checkpointing only as ADR-023 allows |
| Prompt masking | on: loss only on the answer record | The model learns to answer, not to repeat the prompt |
| Validation | every 50 steps on all 50 validation examples (`val_batches: -1`), its time included in the run estimate | Watched, never used to decide (R2-TR-5) |
| Training seed | 2612, recorded per run | |
| Maximum sequence length | a fixed ceiling of 5,376 tokens (the rendered exam prompt, about 4,650, plus a 200-word description, the longest record and a margin) | A longer line is refused by `examples check`; no line is ever truncated (ADR-024). The memory tests run at this ceiling |

**Consequences.** Every setting is written to the run record (R2-TR-4). A change to any setting other than the learning rate in runs 1 to 3 is refused by `lab.train`. Run 4 changes exactly one setting through `--change name=value`; it may not change the training data (domain spec ADR-017).

## ADR-011: Training lines match the exam exactly

**Status:** Superseded by ADR-024 (design review 002, T7). Kept for the record.

**Context.** R2-TD-7. The runner renders the exam prompt through the model's chat template with thinking off (slice 1 ADR-009). `mlx-lm` can apply a chat template itself, but may render it differently (for example, the empty thinking block that thinking-off adds).
**Options.** (1) Chat-format lines, letting `mlx-lm` apply the template; (2) prompt-and-completion lines, the prompt pre-rendered by the same call the runner uses; (3) plain-text lines, fully pre-rendered, without prompt masking.
**Decision.** The contract, not the mechanism: the token sequence of a training line's prompt part must equal, token for token, what the runner feeds the model for the same case, and the answer part is the record's JSON followed by the end-of-turn token. P5-C01 tests options 2 then 1 against this contract and records which one holds; option 3 is used only if neither does, and loses prompt masking (recorded as a change).
**Consequences.** A test builds one training line and one runner prompt for the same case and compares their tokens. Training lines are derived files, rebuilt from the frozen training set and the exam prompt, and never committed (they would repeat the 17 KB prompt 500 times).

## ADR-012: Memory limit and the fallback

**Status:** Superseded by ADR-023 (design review 002, T1 and T2): mlx-lm's report lines carry no peak memory, and fewer layers or a shorter prompt cannot close the gap. Kept for the record.

**Context.** R2-TR-1, R2-TR-2; the owner's decision on what to do if lines do not fit (D-S2-20).
**Decision.** `lab.train` runs `mlx-lm` as a child process and reads its report lines, which include peak memory. If a reported peak exceeds 6.5 GB, it stops the child and records the run as stopped for memory. The memory test runs 10 steps on the 10 longest training lines with the planned settings. If it fails: (1) retry with 8 layers, then 4; (2) if 4 layers still fail, stop and bring the owner a shorter exam prompt to approve, used for both training and the exam, with the untrained model re-scored on it so before and after stay comparable. Each change and its reason go in the notebook.
**Consequences.** The full prompt is kept unless memory makes it impossible, and a shorter prompt never enters by the back door.

## ADR-013: Adapters live outside git

**Decision.** Saved copies go to `adapters/run-{NNN}/` in the working folder (already git-ignored). mlx-lm saves flat numbered files (`0000300_adapters.safetensors`) beside one `adapter_config.json`, but loading needs a folder holding exactly `adapters.safetensors` and `adapter_config.json`; so after each save `lab.train` builds `adapters/run-{NNN}/step-{SSSS}/` with the renamed weights and a copy of the config. Each copy's fingerprint, `adapter_sha256`, is the sha256 of the weights file followed by the config file, recorded in the run record and checked again at every scoring; scoring and the final report name it, so the result is tied to exact weights without committing them (design review 002, T5).
**Consequences.** Deleting the working folder loses the adapters but not the evidence; a lost adapter means re-training, not a changed result.

## ADR-023: Our own training step, and the memory guard (owner's decision)

**Context.** Design review 002, T1 and T2. Three facts, checked in the installed mlx-lm source: in training mode the recurrent layers fall back to a token-by-token loop that keeps a 16×128×128 state per token for back-propagation; gradient checkpointing does not cover the output layer, whose logits for 5,000 tokens over a 248,320-word vocabulary are about 2.5 GB; and the printed progress lines carry no peak memory. The practice run already peaked at 6.4 GB on lines of at most 427 tokens, and ran at about 100 tokens a second, so a 900-step run of 5,000-token lines would take about 12.5 hours.
**Options.** (1) A training step of our own that reads the fixed exam instructions without learning from them; (2) train with short instructions and measure with the long ones, which breaks R2-TD-7; (3) shorten the exam prompt for both, about tenfold.
**Decision (owner, 2026-12-28, D-S2-21): option 1.**
- `lab.train` runs a child module of our own, `lab/trainchild.py`. It loads the local pinned snapshot after slice 1's weight checks (offline, no remote code), freezes the base model, applies the LoRA layers itself (mlx-lm's own setup, `lora.train_model`, is not used), writes `adapter_config.json` to the run folder before the first step, and runs our own step loop (forward note FN-003; mlx-lm's compiled loop cannot carry a fresh cache each step).
- Every training line starts with the same fixed prefix: the rendered exam instructions up to the case slot. Their token ids are checked equal to the runner's (ADR-024).
- Each step, the child first runs that prefix through the model, adapter in place, without gradients and in inference mode (the fast kernel), keeping the recurrent states and attention cache. The trained layers read the prefix again every step because the adapter changes; the frozen layers below them read it once (ADR-026).
- It then runs the rest of the line (case, end of prompt, answer) with gradients, continuing from that cache. It computes the output layer only at answer positions, and takes the loss on the answer tokens.
- Validation uses the same two-part step.
- **Gradient checkpointing and the carried cache (N1).** Checkpointing recomputes a layer during the backward pass; a layer that writes into the carried cache would be recomputed from the wrong state, giving silently wrong gradients. So the second part runs without checkpointing by default (it is only about 300 to 700 tokens). Checkpointing is used only if each layer works on its own copy of the cache, and only after the gradient test below passes with it on.
- **Gradient test.** On a short fixture line, the gradients of our two-part step must equal those of a plain full pass with the same instruction tokens excluded from learning, within a small tolerance. It is part of the spike and of the test suite.
- The callback prints one JSON line per step (`step`, `train_loss`, `val_loss` when computed, `peak_memory_gb`, `seconds`). The parent reads these lines to write `loss.csv`.
- The parent also polls the child's physical footprint (the macOS measure that includes GPU memory, read from the system's process information) about once a second, and stops the child above 6.5 GB. The spike records both this figure and mlx's own peak, to show the watchdog sees what the trainer uses (N4). An exit with an out-of-memory message, or killed by the system, is recorded as `stopped-memory`.
- Runs are started under `caffeinate`, so the Mac does not sleep mid-run.
- **The mlx buffer cache is capped (spike finding).** mlx keeps freed memory for reuse, and the Mac counts it: 3 to 5 GB in the spike. The child sets the cache limit to 0.25 GB before the first step. With 4 layers that lowered the footprint from 6.0 GB to 4.3 GB at no cost in speed.
- **Memory follows the learning part (spike finding).** Each trained recurrent layer costs about 0.9 GB per 360 learning tokens (case, end of prompt and answer). The instructions cost little, because they are read without learning. The memory tests therefore use the lines with the longest learning part. The whole-line ceiling (ADR-010) is not what limits memory.

**Fallback, revised from D-S2-20:**
1. 6 layers, then 4, then 1 (the last layer, which uses ordinary attention). Revised from 8, 4, 1 by owner decision D-S2-22: the spike showed 8 layers do not fit.
2. Only then a shorter exam prompt, which the owner must approve. The final report would then show the untrained model under both prompts, and state the gain against the stronger of the two (T17).

**Time ceiling.** The memory test reports seconds per step. If a run's projected time exceeds 10 hours, Claude brings the owner options before run 1.

**Consequences.**
- The model reads exactly the exam's tokens, so trained equals measured.
- Learning does not flow back through the instruction tokens: the adapter learns from the case and the answer, given the instructions. The final report states this.
- Memory with gradients now scales with the case and answer, about 300 to 700 tokens, not 5,000.
- Whether mlx-lm's layers accept a carried cache in training mode is unproven. The spike at the start of P5-C01 proves it, or stops slice 2 and brings the owner options before any example is written.

## ADR-024: Training lines: format and token contract

**Context.** R2-TD-7; design review 002, T7. Read-only checks with the pinned tokenizer found:
- With chat or prompt-and-completion lines, the first 4,653 tokens match the runner's exactly.
- mlx-lm's own mask boundary falls 2 tokens earlier, because it renders without `enable_thinking=False`. Those 2 tokens are the empty thinking block's closing tag and a line break.
- A pre-rendered prompt in prompt-and-completion lines would be wrapped in the template twice.

**Decision.** Lines are prompt-and-completion JSON. `prompt` is the raw user message, exactly what the runner sends: the exam prompt with the case inserted. `completion` is the record's JSON. Our training step (ADR-023) renders every line with the runner's own call: the chat-template rendering now in the runner's generator (`MLXGenerator.render`) moves to `lab.prompt.render_chat(tokenizer, prompt, template)`, and the runner and the training child both call it, with thinking off. The prefix, case and answer boundaries are therefore ours, not mlx-lm's.

**The contract.** The full token sequence of a training line begins with exactly the tokens the runner feeds the model for the same case. After those come the record's JSON tokens and the end-of-turn token. Loss is taken from the first token after the runner's sequence.

**Consequences.**
- A test loads a written line through the same loading code the child uses, and compares its token ids with those the runner passes to generation, position by position. It also checks the three boundaries: prefix, case end and answer start.
- Training lines are derived files under `work/`, never committed. `train run` rebuilds them itself from the hash-checked frozen set and the exam prompt, and records their sha256 values in the run record. It never trains on a `work/` file it did not just build (T10).

## ADR-026: The frozen layers' work is done once (owner's decision)

**Context.** Owner decision D-S2-23. With 6 layers trained, the 18 layers below them never change, so their work on the 4,542 instruction tokens is the same at every step. Reading the instructions took 3.3 of the 5.6 seconds of a step.

**Decision.** Before the first step, the training child runs the frozen layers over the instructions once and keeps their output and their cache. Each step:
- the trained layers read the instructions again from that stored output, because the adapter has changed;
- the frozen layers read the case and answer, continuing from a copy of their stored cache, in inference mode;
- the trained layers read the case and answer with learning, as before.
- In validation the adapter does not change, so the trained layers read the instructions once per pass.

**Safeguards.**
- The split is read from the model's own trainable weights, not from a setting. A trainable weight below the layers is refused.
- Stored work is only ever lent as a copy, because the model writes into the cache it is given.
- In 32-bit numbers, gradients equal the full pass for different lines in turn, after the adapter changes, and with 6, 4 or 1 trained layers; validation equals the full pass (`tests/test_p5c02_reuse.py`). With the full instructions and 1 trained layer, the gap was 3 parts in a million (`notebook/2026-12-28-03.md`).

**Consequences.** Measured on the fixture lines, on the 20-step tracer: about 2.5 seconds a step, down from about 5.4; peak memory 4.78 GB against 4.97 GB, too close to call a saving. A validation pass over 50 lines took 15.9 seconds. In 16-bit numbers the two versions round differently, so losses differ in the second or third decimal place and saved copies are not bit-identical to those of the earlier step. All counted runs use this one version.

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
| Memory tests | JSON, `results/training/memory-test-{NN}.json` (settings, line source and sha256, tested length, peak per step, seconds per step, pass) | yes |
| Selection rule | Markdown, `docs/training/selection-rule.md`, committed before run 1's first score | yes |
| Run record | JSON, `results/training/run-{NNN}/run.json` | yes |
| Loss log | CSV, `results/training/run-{NNN}/loss.csv` | yes |
| Rented model's run | `results/rented/{model}/`: slice 1's `outputs.jsonl`, `run.json`, `metrics.json`, `report.md`, and `summary.md` | yes |
| Scored copy | `results/training/run-{NNN}/step-{SSSS}/` with slice 1's `outputs.jsonl`, `run.json`, `metrics.json`, `report.md` | yes |
| Copy table and choice | JSON, `results/training/selection.json` (the source of truth), and Markdown `selection.md` written from it | yes |
| Test set | JSON Lines + meta, `data/test/test-v{N}.jsonl`, `.meta.json`; review sheets `data/test/review/batch-{NN}.csv` | yes |
| Test-set fingerprints | Text, `data/test/test-v{N}.hashes.txt` (sha256 of each normalised description; read by the seal) | yes |
| Test-set use record | JSON Lines, `data/test/use-record.jsonl` | yes |
| Final result | `results/final/` with one scored folder per model, `paired.json` (unrounded paired difference and interval), and `report.md` | yes |
| Adapters | `adapters/run-{NNN}/step-{SSSS}/` | never |
| Notebook | Markdown, `notebook/{date}-{NN}.md`, one per run, per memory test and for the final test, each starting with the fixed header below | yes |

## Shared contracts

**Training example** (one line of a batch file): `id` (`TD-0001`…), `description` (60 to 200 words), `record` (the answer record from slice 1, unchanged), `group` (one of the seven GS-1 groups), `tags` (slice 1's vocabulary, whose `hidden-instruction` tag marks a planted instruction), `sector` (from `sectors.toml`), `batch` (1 to 5), `written_by` (`claude`), `never_train` (always `false`; the field exists so a gold or test case can never pass as an example).

```json
{"id": "TD-0042", "description": "A regional lender uses a model that ...", "group": "high-risk annex-iii",
 "record": {"tier": "high-risk", "route": "annex-iii", "annex_iii_area": 5, "annex_iii_point": "5(b)", "annex_i_legislation": null,
            "art50_flag": false, "articles": ["Art. 6(2)", "Annex III 5(b)"], "review_reason": null,
            "reason": "The system scores the creditworthiness of individuals, an Annex III use."},
 "tags": ["area-5", "boundary"], "sector": "finance", "batch": 1, "written_by": "claude", "never_train": false}
```

**Run record** (`results/training/run-{NNN}/run.json`), the fields R2-TR-4 requires plus status: `run` (`001`…), `status` (`running`, `complete`, `stopped-memory`, `stopped-owner`, `crashed`; a `running` record whose child process no longer exists is read as `crashed`), `stop_reason`, `repeat_of` (a run number or null), `change` (run 4 only: `{name, value, reason}`), `base_model`, `base_revision`, `training_set` (version and sha256), `line_files_sha256` (`train`, `valid`), `prompt_sha256`, `settings` (method, rank, scale, layers, learning rate, steps, batch size, seed, maximum sequence length, prompt masking, gradient checkpointing, frozen prefix), `memory_test` (the memory-test file it relies on), `peak_memory_gb`, `minutes`, `copies` (list of `{step, adapter_sha256}`), `mlx_lm_version`, `started`, `run_by` (`owner`), all paths repository-relative. Whether a run is counted is never stored: it is derived, true when any `results/training/run-{NNN}/step-*/metrics.json` exists.

**Scored copy** (`step-{SSSS}/run.json`, slice 1's run record) gains `adapter_sha256` (null for the untrained model), `selection_rule_sha256` and `select_py_sha256` (T9).

**Notebook header** (first lines of every notebook entry, read by `lab.train`):

```
run: 003            (or memory-test: 02, or final-test)
change: none        (run 4: name=value, with the reason on the next line)
## Prediction
<the owner's prediction, in their words>
```

**Use-record entry** (one line per final scoring, written only by the runner): `test_set_sha256`, `model`, `adapter_sha256` (or `none`), `settings_sha256`, `prompt_sha256`, `code_commit`, `event` (`started`, `finished`, `failed`, `rescore`), `reason` (re-score only), `date`.

**Selection** (`results/training/selection.json`): `rule_sha256`, `table` (one row per scored copy: `run`, `step`, `answered` from `measures.share_answered.k`, `answered_accuracy` from `measures.answered_case_accuracy.value` with null when nothing was answered, `tier_accuracy` from `measures.tier_accuracy.value`, `adapter_sha256` from the copy's `run.json`), `chosen` (run, step, adapter_sha256), `fallback` (true or false), `frozen` (true once a use-record entry exists).

## Determinism

- Split seed 2611; training seed 2612; spot-check seed per batch, recorded. Scoring is slice 1's: greedy, 400 tokens, thinking off.
- The training step does not pass gradients back through the instruction tokens (ADR-023); the final report says so.
- Training on Apple GPUs is not guaranteed bit-identical between runs; repeatability is therefore claimed for scoring (a saved copy answers the same way every time), not for training itself. This is stated in the final report.

## Repository layout (additions)

```
lab/similarity.py word-trigram overlap, shared by examples and testset (a leaf module)
lab/seal.py       test-set recognition and the use record, used by the case loaders (a leaf module)
lab/examples.py   training examples: checks, mix, sectors, near-copy, spot-check, freeze, line building
lab/trainchild.py the training child: our training step and the per-step JSON callback (ADR-023)
lab/train.py      memory test, tracer, training runs, run records, scoring of saved copies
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

`work/` is added to `.gitignore` in P5-C01. Chat rendering moves to `lab/prompt.py` (`render_chat`), which `examples`, `trainchild` and `bakeoff` all import, so there is no import cycle (T15). Dependency direction: `similarity`, `seal`, `prompt`, `records` are leaves; `examples`, `testset`, `bakeoff`, `evaluate` use them; `train`, `select`, `final` sit on top.

**Commit guard (additions, T18).** The guard also rejects any path under `adapters/` or `work/`, any `*.safetensors`, `*.npz` or `adapter_config.json`, and absolute local paths in committed JSON. It warns, rather than passing silently, when the private list of names is missing or empty.

## Owner-facing conventions

Unchanged from slice 1: one line per command, given exactly, with what appears on screen and how long it takes (R2-LG-1). New: before each run the owner records a prediction (R2-LG-2), and a guide to reading a run comes before the first one (R2-LG-4).

## Changelog

| Date | Change | Reason | Author |
|---|---|---|---|
| 2026-12-27 | First version | Slice 2 requirements and test cases approved | owner/AI |
| 2026-12-28 | Storage row for the rented model's run | ADR-029 | owner/AI |
| 2026-12-28 | ADR-026: the frozen layers read the instructions once; ADR-023 wording to match | Owner decision D-S2-23; measured in P5-C02 | owner/AI |
| 2026-12-28 | Layers 6, then 4, then 1 (owner D-S2-22); buffer cache cap; memory follows the learning part | P5-C01 spike, `notebook/2026-12-28-01.md` | owner/AI |
| 2026-12-28 | Re-check fixes: checkpointing with the carried cache (N1), the child writes the adapter config and sets up LoRA itself (N5), the watchdog measure named (N4), stale ADR references (N6) | Design review 002 re-check | owner/AI |
| 2026-12-28 | ADR-023 (our own training step, memory guard, revised fallback; owner D-S2-21) supersedes ADR-012; ADR-024 (line format and token contract) supersedes ADR-011; ADR-010 validation and fixed length ceiling; ADR-013 step folders and fingerprint; new formats and contracts (memory tests, selection, notebook header, use record, fingerprints); leaf modules; guard additions | Design review 002, themes T1, T2, T5 to T10, T15, T17, T18 | owner/AI |

---

*Developed using the Grounded Vibe Methodology*
