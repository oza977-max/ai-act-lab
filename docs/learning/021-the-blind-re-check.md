# 021. The blind re-check (is the answer key reliable?)

**Step:** build chunk P3-C07, the blind re-label. **Date:** 2026-12-26.

## The lesson before the step

Words first:

- **Answer key.** The exam's correct answers (the gold labels). Every score a model
  gets later is only as good as this key.
- **Blind re-label.** Some days after building the key, a person answers a random
  sample of the questions again without seeing the key's answers. If they
  mostly give the same answers, the key is consistent; where they don't, the case or
  the rulebook is unclear.
- **Cohen's kappa.** Agreement with lucky matches taken out. Raw agreement can look
  high just because most answers fall in a few labels; kappa corrects for that.
  1 is perfect, 0 is no better than chance. The project's target is 0.8.
- **Interval.** With only 20 cases the true kappa could be higher or lower than the
  one measured. The 95% interval is the range it plausibly lies in, found by
  resampling the 20 cases 10,000 times (the bootstrap).

**What usually goes wrong:** the re-check is not really blind (the person
remembers, or something on the sheet hints at the answers), it is done too soon,
or disagreements are argued away instead of fixing the rulebook.

## What we did

1. **Built the tool** (`python -m lab.relabel sample | score | settled`). It refuses
   to sample less than two days after the exam was built, draws 20 cases with a
   fixed random seed, shows only the descriptions, and refuses to score twice,
   because after scoring you have seen the answers.
2. **The review caught a leak.** The first version listed cases by their exam
   number. Every batch of 20 runs in the same order of answers (two prohibited,
   then seven high-risk, and so on), so the number and the order hinted at the
   answer. The fix: shuffle the cases and give them neutral names, R01 to R20.
   You had been shown five descriptions in the old order but had given no answers;
   they came back shuffled.
3. **You labelled all 20** in chat, three days after the build.
4. **Scored.** Only the tier was compared. 19 of 20 the same. Kappa 0.92, interval 0.74 to 1.00. The target of
   0.8 is met; the low end of the interval is below it, so the honest summary is
   "a strong result from a small sample". One more thing matters: 12 of the 20
   were cases Claude had decided, not you. For those, the check compared your
   blind answer with Claude's, and you matched all 12; on the 8 you had judged
   before, you matched 7. Agreement shows the key is consistent, not that it is
   legally right.
5. **Settled the one difference.** R16 (exam case GC-078), a landlord's tenant-screening tool that
   uses credit reports. You had said needs-human-review (is renting "credit"?) and
   now said high-risk. You settled it as high-risk: recital 58 says
   creditworthiness scoring decides access to "essential services such as housing,
   electricity, and telecommunication services", and the Commission's draft
   guidelines define creditworthiness as the ability to pay for services as well as
   credit.
6. **Fixed the rulebook, not just the case.** A disagreement that reveals a gap
   becomes a rule (requirement GS-8). Rulebook v3 says creditworthiness covers
   ability-to-pay checks that decide access to credit or an essential service. The
   prompt was regenerated (v3). All 100 cases were checked against the new rule;
   only R16 changed.
7. **Kept the exam's mix.** Moving R16 would have made 31 Annex III high-risk and 9
   needs-human-review, against the agreed 30 and 10. You chose to swap: a plain
   buy-on-credit case was retired and a new hard case added (debt-collection
   scoring: is scoring debts people already owe "creditworthiness"? The law does
   not say), which you judged needs-human-review. The result is exam v2. Exam v1 is
   kept unchanged; the re-check result is recorded against v1, which it measured.

## What you just learned

- A test of the answer key is as important as a test of the model: a shaky key
  makes every later score shaky.
- "Blind" has to be checked, not assumed: the leak here was in the numbering, not
  in anything that said an answer.
- One small sample gives a wide interval; report the range, not only the number.
- Know whose answers you are checking: most of this sample was Claude's, so the
  check also tested Claude's clear-cut calls against your judgement.
- The new rule now sits in the model's prompt, so the prompt nearly gives away
  the two cases it came from; Phase 4 results must say so.
- When two careful readings of the law differ, either the rulebook gets a rule or
  the case stays "needs human review". Here you chose a rule, and the evidence
  (recital 58) supports it.

## Check questions

1. Why can raw agreement of 95% overstate how consistent the labels are, and what
   does kappa do about it?
2. The interval was 0.74 to 1.00. What would you say to a colleague who reads
   "kappa 0.92" and concludes the key is proven above 0.8?
3. Why did changing one answer lead to a new rulebook version and a new exam
   version, instead of just editing the case?
