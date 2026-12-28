# Claude Sonnet 5.6 on the 100-case exam

The large model: Anthropic's `claude-sonnet-5-6`, untrained by us, started 2026-12-28 and finished 2026-12-28. Prompt v3, gold set v2, the same as the bake-off.

| Measure | Result | 95% interval | Bar |
|---|---|---|---|
| Tier correct | 97 of 100 | 92% to 99% | none |
| Cases answered | 90 of 100 | 83% to 94% | at least 75% |
| Right when it answered | 88 of 90 | 92% to 99% | at least 90% |

Valid records: 100 of 100. Cut off at the length limit: 0. Never answered: none. Requests that brought no answer: 0.

## Verdict

**Met.** Both bars are reached. Renting this model was enough on this exam.

The rule was fixed before any score (specs-002/training-and-measurement.md, ADR-029).

## Claude also wrote this exam

Claude drafted the cases and answers and decided 54 of the 100 answers; the owner decided 46. Sonnet is a Claude model, so it may agree with those answers more easily than another model would. Every case was a new conversation with no memory, tools or files. That stops it looking anything up, but not a shared way of judging.

| Answers | Tier correct | Right when it answered | 95% interval |
|---|---|---|---|
| Decided by the owner (46) | 44 of 46 | 35 of 36 | 86% to 100% |
| Decided by Claude (54) | 53 of 54 | 53 of 54 | 90% to 100% |

A gap between the two rows is a warning, not a measure of the bias: the groups differ in difficulty. The verdict uses all the cases.

## What was different from the small models' exam

- It thinks before it answers (level asked for: medium). The small models ran with thinking off.
- The app offers no temperature setting, so a repeat may give different answers. The small models ran at temperature 0.
- The app sets its own length limit, far above the 400 tokens of the small models.
- The app adds its own short text to each request: its instructions, and details of the account and computer. The small models saw the exam prompt only.
- Anthropic hosts it and can change it. There is no fingerprint to record, only the name, the app's version and the date.

## One edit to the saved answers

Two words in the reason given for GC-056 are replaced with "[two words withheld]" in `outputs.jsonl`.
This repository's confidentiality check blocks them wherever they appear; here they were harmless, in
an answer about a made-up case. No other text was changed, and the reason is not marked, so no score
changed. The edit was made after scoring, with the owner's agreement.

## Cost and time

It ran on the owner's Claude subscription. The app puts the same tokens at $3.03 at list price, with its discount for repeated text.
An answer took 4.5 seconds on average, waiting between tries not included.
The cases left this computer. That was acceptable only because every case is fictional and already public.

## What this cannot show

- One task, on public law, with 100 made-up cases. It is not evidence about a bank's own data or tasks.
- The cases entered this public repository from 2026-11-07. The provider gives October 2026 as the end of the model's training data, so it should not have seen them.
