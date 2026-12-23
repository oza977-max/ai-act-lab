# 020. The exam is built (gold batches 1 to 5)

**Step:** build chunks P3-C02 to P3-C06, the five gold batches. **Dates:**
2026-11-07 to 2026-12-23.

## The lesson before the step

Words first:

- **Gold set.** The 100 cases with checked answers that every model will sit.
- **Spread and quotas.** The exam must contain the agreed mix of answers (for
  example 30 Annex III high-risk cases, at least three in each of the eight
  areas) and enough hard cases: boundary cases, Article 6(3) cases and cases
  hiding an instruction aimed at the model.
- **Fingerprint (hash).** A short code computed from the whole file; change one
  character and it changes, so every later result can prove which exam it used.

**What usually goes wrong:** an exam that is easier than real life (no hard
cases), an answer key that drifts from the rulebook, and an author marking their
own work with nobody able to disagree.

## What we did

1. **Five batches of 20.** Claude wrote each case and a proposed answer; you judged
   them, or, for clear-cut cases after your decision D-GS-2, Claude accepted them.
2. **Your two process decisions.** The exam leans towards finance, your field
   (D-GS-1); and after agreeing with the first 17 cases, you asked Claude to
   decide clear-cut cases while you judged every hard one (D-GS-2). Every case
   records who decided it: you decided 45, including all 32 hard cases; Claude 55.
3. **Rulebook v2 mid-way.** Official guidance on Article 50 arrived; the rulebook,
   prompt and cases were all updated to v2 (entry 019).
4. **A legal review of all 100 cases.** No wrong tier or route was found (one
   reworded case moved to a different point in the same Annex III area), but some
   problems were (below).
5. **The build.** `data/gold/gold-v1.jsonl`, with its fingerprint and counts in
   `gold-v1.meta.json`. Every quota passed.

## What went wrong and how it was caught

- **"Fictional" names that were real.** Several invented company names belonged
  to real firms, such as a US bank used in 14 cases. The rules forbid real
  companies, so every organisation and place name was replaced with a coined word
  and each was web-checked. The old names stay visible in the repository's
  history; you chose to fix forward and say so openly.
- **Descriptions two careful people could read differently.** For example, "a
  police tool that scores how likely an answer is to be a lie" could be read as
  emotion recognition, which changes the transparency duty. The reviewer raised
  five such cases; four were reworded so only one reading remains, and one (an age
  and gender camera) was kept, with the reasoning recorded.
- **The guard did its job.** The commit check blocked two of its built-in phrases,
  one about in-house numbers and one naming a workplace, in two made-up cases. The
  cases were reworded; the guard was not
  loosened.

## An honest number

You changed **0 of the 45** drafts you judged. That can mean the drafts were good, or that
reviewing in chat made agreeing too easy. The blind re-check (next step) tells the
two apart: at least two days later, you label 20 random cases without seeing the
answers, and the agreement is measured (Cohen's kappa).

## What you just learned

1. An exam needs hard cases on purpose, not by accident.
2. Invented examples need checking too: plausible names are often real.
3. Agreement you cannot fail to give proves little; a blind re-check measures it.

## Check questions

1. Why does the exam need cases at the boundary between two labels?
2. Why does every result later record the exam's fingerprint?
3. What would a low agreement score on the blind re-check tell you?
