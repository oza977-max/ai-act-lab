# 022. Choosing the candidates (checking the model builds)

**Step:** build chunk P4-C00, the candidate-builds check. **Date:** 2026-12-26.

## The lesson before the step

Words first:

- **Base model.** The model we will fine-tune. Training polishes what a model can
  already do, so the starting point matters.
- **Bake-off.** Every candidate sits the same exam with the same instructions before
  any training, so the choice rests on measurements, not on reputation.
- **4-bit build.** A copy of a model shrunk so it fits a laptop: each weight is stored
  in about 4 bits instead of 16. Someone has to make that copy; often it is not the
  original developer.
- **Supply chain.** Where a downloaded file really came from. A model file can carry
  hidden code (old "pickle" formats can run programs when opened), so this project
  accepts only the safe `safetensors` format, pins the exact version, and checks each
  file's fingerprint.

**What usually goes wrong:** downloading a copy that is not what it says, comparing
models under different settings, and blaming a model for a packaging mistake.

## What we did

1. **Looked before downloading.** For each candidate we read its public pages: who
   made the 4-bit copy, which files it holds, its size and licence, and what its
   developer says about training data. Nothing was downloaded.
2. **Found two problems.** EuroLLM had no copy from a known group, only uploads by
   unknown individuals. OLMo's copies were flawed: one labelled "chat" was really
   made from the untrained base model.
3. **You decided:**
   - make our own EuroLLM copy from the developer's release (D-BO-2);
   - add MiniCPM5-1B, the one newer model that met the same rules (D-BO-1);
   - drop OLMo (D-BO-3);
   - read and accept the Llama and Gemma terms yourself (D-BO-4).
   When the original EuroLLM turned out to need a signed-in account, you chose its
   newer release, 2512, from the same developer.
4. **Downloaded and checked.** Every weights file's fingerprint matched the one
   published for it on Hugging Face (for four models, by the group that made the 4-bit
   copy; for EuroLLM, the developer's original, before we shrank it ourselves; our own
   copy's fingerprint is recorded so later runs can check it). We shrank EuroLLM to 4 bits on the Mac with mlx-lm's standard settings and
   deleted the 3.3 GB original.
5. **Load-tested all five.** Each loads in about 2 seconds, answers one case in 1 to 4
   seconds, and uses at most 1.2 GB of memory (the limit is 6.5 GB). None wrote a
   correct answer record yet; that is normal before training and is what the
   bake-off will measure.
6. **Kept the exam the same for everyone.** Llama's chat template writes today's date
   into the prompt, so a re-run on another day would have sent it a different exam.
   The registry now fixes that date. The review caught this.
7. **Fixed a packaging fault, not a model fault.** Gemma's copy forgot to list its
   "end of turn" signal, so it kept talking until the word limit. The registry now
   adds that signal for Gemma, so it is not marked down for someone else's mistake.

## What you just learned

- Check a download against the original developer's page before trusting it.
- "Same conditions" includes the small settings, like when a model stops.
- A requirement can change when the facts change, as long as the change and the
  reason are written down (BO-1 now lists five candidates).

## Check questions

1. Why does this project accept only `safetensors` files?
2. Gemma's first test answer ran on forever. Why would scoring that as Gemma's
   result have been unfair?
3. We swapped EuroLLM for its newer release. What makes that a fair swap rather than
   moving the goalposts?
