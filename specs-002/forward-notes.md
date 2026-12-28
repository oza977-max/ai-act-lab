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

**Status:** open.

---

*Developed using the Grounded Vibe Methodology*
