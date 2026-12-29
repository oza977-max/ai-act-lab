# Batches 01 and 02: how they were written and checked

**Status: ready for the owner's spot-check, not yet checked by a person.** The 74 examples that retold exam cases have been rewritten. A check by meaning now finds no close retelling (see `exam-overlap-check.md`), and the blind label check of the rewritten examples agreed on 72 of 74. The owner settled the other two.

**Written by:** Claude, checked by a second Claude agent that did not see the answers,
and **not yet checked by a person**. Batch 1's ten-example sheet for the owner is ready at
`data/train/spotcheck/batch-01.csv`, with no verdicts filled in. Batch 2 has no sample yet:
it can be sampled only after batch 1 is accepted.

## What was written

Each batch has 100 examples (batch 1: TD-0001 to TD-0100; batch 2: TD-0101 to TD-0200). Each
example is a made-up description, 60 to 200 words, of a fictional organisation's AI system,
paired with a full answer record under guideline v3. Claude wrote them without reading the exam
cases. The check script compared them with the exam by script and showed only ids.

| Group | Batch 1 | Batch 2 |
|---|---|---|
| prohibited | 10 | 10 |
| high-risk, Annex III | 28 | 28 |
| high-risk, Annex I | 5 | 5 |
| transparency-only | 18 | 18 |
| minimal | 18 | 18 |
| needs-human-review | 15 | 15 |
| out-of-scope | 6 | 6 |

- **Annex III areas** (batch 1 / batch 2): area 1: 2 / 2, area 2: 2 / 2, area 3: 2 / 2, area 4: 4 / 4,
  area 5: 13 / 12, area 6: 2 / 2, area 7: 2 / 2, area 8: 1 / 2. All eight areas appear in both batches.
- **Review reasons** (each batch): 5 unsettled-law, 6 missing-fact, 4 conflicting-facts. Every
  review example names at least one article.
- **Finance share by the keyword check:** 68 of 100 in batch 1 and 66 of 100 in batch 2.
- **Tagged boundary:** 34 in batch 1 and 36 in batch 2. **Planted instructions to the model:** 5 in each.
  **Article 6(3) results:** 4 in each.
- **The check script** (`python -m lab.examples check`): 100 written and 100 kept in each batch,
  with 0 removed for any reason. The closest pair to an exam case scores 0.09 in batch 1 and 0.11 in
  batch 2. The closest pair of examples scores 0.05 within batch 1 and 0.16 across both batches. A near-copy is anything above 0.5.

## The blind second check

A second Claude agent read only the guideline and the descriptions. It did not see the answers.
It labelled every example, and a script compared its labels with Claude's. First-pass
agreement, as measured:

| | Batch 1 | Batch 2 |
|---|---|---|
| Same label (tier, and route for high-risk) | 97 of 100 | 100 of 100 |
| Same Article 50 flag | 99 of 100 | 100 of 100 |
| Same label, Annex III point and flag | 94 of 100 | 99 of 100 |

**How each disagreement was settled from the guideline:**

- **Batch 1, TD-0030 and TD-0031** (agent wrote Annex III "2(a)"): the label was the same. Annex III
  point 2 has no lettered sub-points, so "2" stands and nothing changed. The batch 2 agent was told
  this format fact, though not any answer, which may have helped it agree on that point.
- **Batch 1, TD-0034** (agent set the Article 50 flag): a sentence about the tool writing notes made
  the flag depend on the exceptions for crime-detection systems, which the guideline keeps out of
  examples. The sentence was replaced with a neutral one, and the label is still high-risk with no flag.
- **Batch 1, TD-0083 and TD-0084** (agent said high-risk, Claude said needs-human-review): the
  agent's reading was reasonable. A care home place can count as housing, and income protection is
  usually treated as health insurance. So these cases were not clearly unsettled. Both were replaced
  with new review examples on the two questions the guideline itself leaves open: scoring debts
  people already owe, and a fraud score that alone decides who gets credit.
- **Batch 1, TD-0026**: the labels agreed. The agent pointed out that a talking avatar also generates
  video, which could add Article 50(2). The description now uses a text chat assistant, so 50(1) alone is clear.
- **Batch 2, TD-0132** (agent chose Annex III 3(a), admission, over 3(c), level of education): the
  description now says pupils stay in the same school and the track sets the level of teaching, so 3(c) is clear.
- **Batch 2, TD-0131, TD-0136 and TD-0138**: the labels agreed, but the agent called them close.
  The descriptions were tightened. The exam is now run by a vocational training institute. The border
  drones detect people without identifying them by face. The referendum messages target interests
  rather than fears, which keeps them away from the manipulation ban.

The agent re-labelled all eight changed examples blind. All eight matched on label, point and flag.
In all, 4 of batch 1's examples were rewritten or replaced (TD-0026, TD-0034, TD-0083, TD-0084) and
4 of batch 2's were clarified (TD-0131, TD-0132, TD-0136, TD-0138). No record changed its label
without the description changing with it.

**Still close, by both agents' account:** debts already owed that also decide access to a service
(TD-0082, TD-0180, TD-0182), and critical-illness and long-term-care cover (TD-0181, TD-0183). All of
these are needs-human-review with `unsettled-law`, as the guideline directs.

## What this does not show

Both checks were done by Claude agents. Two Claude agents may share the same blind spots, so their
agreement is not proof that the labels are right. Only the owner's spot-check is a person's
judgement. Until it is done, treat these batches as unchecked by a person.

## Replacements after the exam overlap check

**Why.** A check by meaning found that 74 examples retold exam cases (`exam-overlap-check.md`). The
owner chose to replace them, and then set the bar: an example must not be a *close retelling* of an
exam case. Sharing a rule and its deciding facts in a different product or decision is allowed,
because the examples have to teach the same rules the exam tests.

**How.** The original writer, who still had not read the exam, rewrote each of the 74 in a different
kind of organisation, user and decision, keeping its id, answer and tags. A separate agent that had
read the exam then checked them by meaning. Rewrites went back to the writer by id only, with a
hint about the kind of setting to avoid but no exam text.

| Round | Examples rewritten | Close retellings found afterwards |
|---|---|---|
| 1 | 74 | 18 |
| 2 | 18 | 3 |
| 3 | 3 | 1 |
| 4 | 1 | 0 |

In the last three rounds only the rewritten examples were re-checked; the other examples had not
changed since the round-1 check, which found no other close retelling.

**What did not change.** Answers, groups, Annex points, Article 50 flags, review reasons, boundary
tags (34 / 36), planted instructions (5 / 5) and Article 6(3) results are as in the tables above.

**The check script after the last round** (`python -m lab.examples check`):

| | Batch 1 | Batch 2 |
|---|---|---|
| Kept | 100 of 100 | 100 of 100 |
| Closest pair with an exam case | 0.11 | 0.09 |
| Closest pair within the batch | 0.06 | 0.16 |
| Finance share by keyword | 64 | 65 |

**The blind second check on the rewritten examples.** A fresh Claude agent read only the guideline
and the current text of the 74 rewritten examples, without the answers, and labelled them. (An
earlier run had stopped at an automated safety check, and its answers did not match the cases it was
given, so they were not used.) A script compared its labels with the writer's. As measured:

| | Of 74 |
|---|---|
| Same label (tier, and route for high-risk) | 72 |
| Same Article 50 flag | 74 |
| Same label, Annex III point and flag | 72 |

**The two disagreements were settled by the owner as review.** For TD-0181 (critical illness
add-on) and TD-0183 (long-term care rider), the writer said needs-human-review with `unsettled-law`
and the agent said high-risk under Annex III 5(c). A trial rewrite of both around a different 5(c)
wording question was labelled blind by another fresh agent, which again said high-risk (close calls),
and it was withdrawn. The owner decided to keep both as needs-human-review with `unsettled-law`,
unchanged, because whether cover that pays money on illness but pays for no treatment counts as
health insurance is treated as open. Neither is life insurance. TD-0181's reason sentence had said the
question was "health or life", which does not hold, since either would make it high-risk; it now
names the open question instead. TD-0183's reason already named it and did not change. No
description changed.

The agent also marked three agreed cases as close calls: TD-0034 (it named Annex III 1(a) as an
alternative point; fingerprint comparison of crime-scene marks is not remote identification, so 6(c)
stands), TD-0093 (agreed as conflicting-facts) and TD-0150 (generated clips of a real car model might
also count as a deep fake under Article 50(4); the flag is the same either way). None was changed.

Batch 1's ten-example sheet was drawn again from the rewritten batch. It has the same ten ids, six of
them with new text.

## The owner's spot-checks

**Batch 1:** all ten drawn examples judged right, so the batch is accepted.

**Batch 2:** nine right, one wrong, so that answer was corrected and the batch is accepted. The
owner judged TD-0183 (pricing a long-term care rider from members' health data) to be high-risk
under Annex III 5(c), not needs-human-review: cover that pays for care is health insurance pricing,
not an open question. This reverses the owner's earlier call on TD-0183 in the blind-check section
above. TD-0181 (a lump sum paid on diagnosis, covering no treatment) stays needs-human-review. Only
the answer changed, not the description. Batch 2 now has 29 high-risk Annex III examples and 14
review examples, instead of 28 and 15.

The owner judged in chat; Claude filled in the sheets from the owner's answers.
