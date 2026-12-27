# 023 — The licence rules: deciding before the scores

*26 December 2026. Phase 4, step 2 (P4-C01).*

## The lesson before the step

*(Added on 27 December 2026: the end-to-end check found this entry had no lesson or recap section.)*

A licence is the set of rules a model's maker attaches to it: who may use it, for what,
and on what terms. This step writes down which licences are acceptable *before* any model
is scored. What usually goes wrong: the rules get written after the results, and quietly
bend to fit the model that scored best.

## What we did

Before any of the five candidates sits the exam, we wrote down which licences a European
compliance team could accept, checked each candidate against them, and you approved the
rules. The file is [docs/bakeoff/licence-criteria.md](../bakeoff/licence-criteria.md).

## Why the rules come first

A model can score well and still be unusable: its licence might cap commercial use, let
the maker change the rules, or hide what it was trained on. If the scores came first,
it would be tempting to bend a rule for the winner. Committing the rules first, with the
date in the repository's history, makes that impossible to do quietly. It is the same
idea as the blind re-check in entry 021: decide before you can be influenced.

## The rules in one breath

Three must-haves: commercial use allowed; a fine-tuned version can be used and shared;
the intended use (a triage aid with human review) is not forbidden. Four nice-to-haves:
terms the maker cannot change later; training data described; an open, standard
licence; no promise to cover the maker's legal costs and no foreign court tied in.
Fail a must-have and the model cannot be chosen. Anything else short of a full pass
becomes a written condition.

## What came out

- **Acceptable:** MiniCPM5-1B and EuroLLM. Apache 2.0, and their training data is described.
- **Acceptable with conditions:** Qwen (says nothing about its training data), Llama and
  Gemma (custom terms the maker can update, clauses against unlicensed legal or financial
  practice, California courts; Llama also asks you to cover Meta's legal costs if
  someone makes a claim over your use).
- **Excluded:** none.

## What went wrong, and how it was caught

- The first draft passed MiniCPM5 on "training data described by kind and amount", but its
  card never states the amount. Review caught it; you decided that publishing the
  datasets themselves counts, and the rule now says so for every model.
- The draft said no score existed, yet Qwen was scored in October's practice run. Review
  caught it; the document now discloses it. A practice score on different cases decides
  nothing, but a public repo must say it existed.
- A rule must fit every candidate the same way. Two reviews found cells that did not
  match their own rule's wording (Apache's notice duties, its voluntary indemnity) and
  fixed the wording, not the cells.

## What you just learned

- Rules decided before the evidence cannot be bent to fit it; the commit date proves the order.
- A licence check has must-haves (fail one and the model is out) and nice-to-haves (fall
  short and it becomes a written condition).
- A rule must read the same way for every candidate: when a cell did not fit the rule, the
  wording was fixed, not the cell.

## Check questions

1. Why would writing these rules after the scores weaken the bake-off, even if the rules
   came out the same?
2. Llama and Gemma are "acceptable with conditions". Name one condition a firm would have
   to meet to use Gemma.
3. Why is the maker's country recorded but not used as a rule?
