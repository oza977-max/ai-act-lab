# Forward notes (slice 2)

Append-only. Each entry names the chunk that raised it, the decision or debt, and the
chunks it binds. When a chunk discharges an entry, mark it consumed in place; never delete.

## FN-001 (raised by the P5-C01 spike, 2026-12-28)

**Decision:** training starts with 6 layers, then 4, then 1 (owner D-S2-22). The training
child caps the mlx buffer cache at 0.25 GB before the first step. Memory follows the learning
part (case, end of prompt and answer), at about 0.9 GB per trained recurrent layer per 360
learning tokens.

**Binds:**
- P5-C01 tracer: `lab.trainchild` sets the cache cap, and its default is 6 layers. The spike's
  gradient test becomes a unit test that runs in float32, because bfloat16 rounding alone
  gives about 5% differences.
- P6-C01: `examples check` reports each line's learning-part length.
- P6-C09: the memory test uses the 10 lines with the longest learning part, not the longest
  whole lines.

**Status:** P5-C01 part consumed by P5-C01 (2026-12-28): `lab.trainchild` caps the cache at
0.25 GB from its config, `lab.train` defaults to 6 layers, and the gradient test is
`tests/test_p5c01_gradient.py` (float32). The memory test already orders lines by learning part
(`order: longest-learning-first`). P6-C01 and P6-C09 parts still open.
P6-C01 part consumed by P6-C01 (2026-12-28): the batch report lists each line's learning part.

## FN-002 (raised by P5-C01, 2026-12-28)

**Decision:** the memory guard watches two figures and stops the child if either is above
6.5 GB: the physical footprint, read every 0.25 s, and mlx's own per-step peak. The first real
tracer showed mlx's peak (3.95 GB) above the footprint read once a second (3.49 GB), so a
once-a-second footprint alone can miss a short spike.

**Binds:** P6-C09 (the frozen memory test reports and passes on both figures) and P7-C01
(`train run` uses `lab.train.run_child` unchanged; `run.json`'s `peak_memory_gb` stays the
footprint peak, and the mlx peak per step stays in `loss.csv`).

**Status:** open.

## FN-003 (raised by P5-C01, 2026-12-28)

**Decision:** `lab.trainchild` runs its own step loop instead of mlx-lm's `train()`, because
that loop compiles its step with `mx.compile`, which cannot carry a fresh cache object each
step. LoRA setup, the optimiser (Adam) and the save format follow mlx-lm; saves are flat
`NNNNNNN_adapters.safetensors` files beside one `adapter_config.json`, as mlx-lm writes them.

**Binds:** P7-C01 (runs use the same loop; record the deviation in the run record's
`settings` as `"loop": "lab.trainchild"`), and the final report's method section (P8-C08).

**Status:** open.

## FN-004 (raised by P5-C01, 2026-12-28)

**Decision:** `lab.seal` is minimal: a case file is sealed if it holds a `T-` id, or if a
description's sha256 after Unicode NFC and whitespace collapsing is listed in a
`data/test/*.hashes.txt`. Both case loaders (`bakeoff.load_exam`, `evaluate.load_gold`) refuse
a sealed file.

**Binds:** P8-C01. It owns the normalisation and must change the writer of `*.hashes.txt` and
`seal.description_sha256` together; it adds `--final`, `use_entries` and `append_use`.

**Status:** open.

## FN-005 (raised by P5-C01, 2026-12-28)

**Decision:** a `--limit` trial written inside the repository must be under `work/` (never
committed); a trial in a scratch folder outside the repository, as slice 1's end-to-end check
uses, stays allowed. `evaluate --trial` scores only a partial run and marks its report and
`metrics.json` as a trial, not evidence; `evaluate` without `--trial` refuses a partial run.

**Binds:** P7-C01 (`train score` never uses `--limit`), P8-C10 (the slice 2 closure scores
trials only with `--trial`).

**Status:** open.

## FN-006 (raised by P6-C01, 2026-12-28)

**Decision:** `examples.check_batches` is the only place that decides which examples are kept; it
works them out from the batch files each time and never edits them. The confidentiality guard
blocks some common words in committed files, so examples must be written without them.

**Binds:** P6-C02 and P6-C03 (sample and freeze from `check_batches`; keep a rejected batch as
`batch-NN.rejected-R.jsonl`; record corrections in the spot-check file; `freeze` also checks that
the near-copy settings have not changed since batch 1), P6-C04 to P6-C08 (wording), P8-C01 (uses
`lab.similarity` and the same threshold).

**Status:** open. P6-C02 has done its part: it samples from `check_batches`, keeps each rejected batch
and records corrections. For the freeze (P6-C03): a batch's spot-check file holds
`accepted_sha256`, the fingerprint of the batch file the owner's check accepted; `freeze` must
refuse a batch whose file no longer matches it.

---

*Developed using the Grounded Vibe Methodology*
