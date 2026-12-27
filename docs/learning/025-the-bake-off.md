# 025 — The bake-off: five models sit the exam

*27 December 2026. Phase 4, step 4 (P4-C03). You ran this one yourself.*

## The lesson before the step

*(Added on 27 December 2026: the end-to-end check found this entry had no lesson or recap section.)*

Each candidate sits the same exam, untrained, so we know where each one starts before
any fine-tuning. What usually goes wrong: reading only the headline score, when the saved
answers show *why* a model scored what it did.

## What you did

You gave all five candidates the same exam: the same prompt (v3), the same 100 cases
(exam v2), the same temperature and length limit, on your laptop. Then you scored each one and repeated one
run to check that results do not change between runs.

## What happened

| Model | Tier correct | Valid records | Seconds per case | Memory |
|---|---|---|---|---|
| Qwen3.5-0.8B | 0 of 100 | 1 | 5.7 | 1.71 GB |
| Llama 3.2 1B | 0 of 100 | 0 | 8.8 | 1.50 GB |
| Gemma 3 1B | 2 of 100 | 16 | 7.0 | 1.50 GB |
| MiniCPM5-1B | 0 of 100 | 0 | 6.0 | 1.36 GB |
| EuroLLM-1.7B | 0 of 100 | 0 | 13.8 | 2.08 GB |

The repeat of Gemma gave 100 of 100 identical labels, and identical answers word for word.

## What it means

Untrained, none of the five can do the job reliably: at most 16 of 100 answers were
valid records, and the best tier score was 2 of 100. That is not a failure of the
project. It is the starting line, and it is the reason for fine-tuning. Each model
failed in its own way:

- Qwen nearly always writes the full record, but its fields contradict each other.
- Llama often gets stuck listing article numbers, or repeating a sentence.
- Gemma mostly writes essays; its valid records repeat the prompt's example.
- MiniCPM5 often lists article after article and never closes the record, or closes it
  without its last fields.
- EuroLLM never starts a record; it writes headings or questions and repeats them.

**Look behind the headline.** Gemma "won" with 2 correct, but all 16 of its valid
records repeat the prompt's worked example (12 exactly, 4 with a few words of the reason
changed). Copying is not skill. A score is only as good as what produced it, which is
why we read the saved answers, not just the number. Even Claude's first reading of them
went too far in places, and the independent review corrected it.

**The repeat matters.** Gemma gave identical answers twice, so its score did not change
between the two runs. That suggests a later change in score is unlikely to be run-to-run noise on this setup. It does
not remove the other uncertainty: 100 cases is still a small exam.

## Terms

- **Zero-shot:** asking a model to do a task with instructions only, no training and no
  solved examples to learn from.
- **Valid record ("readable"):** an answer that can be read as the record and passes
  all its rules (for example, a route only for high-risk). Format compliance is the share
  of answers that are valid records.

## What you just learned

- An untrained score is a starting line, not a verdict on the project.
- Read the answers behind a score: Gemma's 2 correct came from copying the prompt's example.
- Gemma's repeat run gave identical answers, so on this Mac its result did not change
  between runs; that does not make 100 cases a large exam.

## Check questions

1. Gemma scored 2 and the others 0. Why is that not evidence that Gemma understands the Act better?
2. If none can do the job reliably untrained, what should the choice between them rest on?
3. Why repeat a run at all, if the settings say the model never uses randomness?
