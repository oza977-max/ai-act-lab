# Bake-off recommendation

Written by Claude on 2026-12-27, after reading `comparison.md`, every candidate's saved
answers, the licence criteria and the practice-run notebook. This is a recommendation,
not the decision: the owner chooses, and the choice is recorded in the decisions log
(`docs/00-plan.md`).

## What the bake-off can and cannot tell us

Untrained, no candidate can do the job reliably:

- The best tier score was 2 of 100, and both came from copying the prompt's example.
- On tier accuracy every interval overlaps, so the scores cannot separate the candidates.
- On format there is a difference. Gemma produced 16 valid records out of 100, all of them
  repeating the example, and Qwen produced 1.

Nothing measured here shows which model will be best after fine-tuning. What the bake-off
does show is each model's starting point: what kind of mistake it makes, its speed, its
memory and its licence. The recommendation rests on those, together with the one training
measurement we have.

## Recommendation: Qwen3.5-0.8B

1. **It is the only candidate known to train on this Mac.**
   - In the October practice run (`notebook/2026-10-27-01.md`, on other data), it trained
     only with batch size 1 and gradient checkpointing. Short memory tests peaked at
     6.4 GB with 8 layers and 7.1 GB with 16, against 8 GB of memory; the run used 8.
   - After 300 steps, 16 of 20 held-out answers were usable. That is far too few cases to
     be a measurement, but it does show that this model can learn a fixed answer shape here.
   - The other four have more parameters (1 to 1.7 billion, against 0.8). Their training
     memory has not been measured, and it is likely to be higher. With 6.4 GB already used,
     the margin is small.
2. **Its failure is the kind we expect training to fix.**
   - It almost always writes the shape of the record: 96 of 100 answers are a closed record
     with all nine fields.
   - But only 1 of 100 is a valid record. The content is mostly wrong or copied, not just
     contradictory: 80 say "minimal" yet give an Annex III route, and 87 repeat the
     example's point 4(a).
   - So it is not closest to a correct answer. It is closest to the right shape (nine
     fields, closed), with wrong content. Fine-tuning shows the model consistent examples of both. We expect
     form to be the easier part, but nothing here measures that.
   - The other models mostly fail in other ways. Llama loops, Gemma writes essays,
     EuroLLM never starts a record, and 56 of MiniCPM5's 100 answers never close the
     record.
3. **The licence is open, with one condition.** Its Apache 2.0 licence passes every rule
   except L5, because the developer does not say what data the model was trained on. The
   condition is that we accept this and record it. Not a rule, but worth knowing: its
   model card names prototyping, fine-tuning and research as intended uses, so a firm
   planning production use should read the card first.
4. **It is fast at answering.** It took 5.7 s per case, the quickest, though that time
   also depends on how long each model's answers run. Its peak memory while answering
   (1.71 GB) was the second highest.
5. **It is the plan's baseline.** The plan named it as the baseline before any result.
   Nothing in the bake-off contradicts that.

## The strongest alternative: MiniCPM5-1B

- **Licence:** it passes every licence rule, and its developer publishes the training
  corpora. EuroLLM is the only other candidate that passes every rule, and MiniCPM5 is
  smaller and faster than EuroLLM.
- **Memory:** it used the least memory while answering of all five (1.36 GB). Its training
  memory is unknown, and with 1 billion parameters it may not fit in 8 GB.
- **Format:** it is further from the answer format.
  - 56 of 100 answers never close the record.
  - 37 close it without the last two fields.
  - The 7 complete records break the record rules.
- **When to choose it:** if knowing the training data matters more to you than a model
  already shown to train on this Mac. Choosing it means first checking that it fits in
  memory for training.

## Why not the others

- **Gemma 3 1B:** its 2 correct answers came from copying the example, and most of its
  answers are essays. Its custom terms carry conditions on five criteria (L2, L3, L4, L6,
  L7).
- **Llama 3.2 1B:** it loops, in about half its answers on article numbers. Its custom licence carries the
  same five conditions, including the "Built with Llama" notice.
- **EuroLLM-1.7B:** its licence is clean and it comes from the EU. However:
  - it never started a record;
  - it was the slowest (13.8 s per case) and used the most memory while answering
    (2.08 GB);
  - with 1.7 billion parameters, it is the least likely to fit for training.

## The honest risk

Judgement is the hard part, and nothing here measures which model will learn it best. If
Qwen3.5-0.8B plateaus after training, there are two fallbacks:

- **MiniCPM5-1B.** It has already been measured on the pinned exam, so a later comparison
  stays fair. It would first need a check that it fits in memory for training.
- **The 2B stretch model.** It has not been run on the pinned exam. It would need that run
  first, and the practice run suggests its training memory would be tight.
