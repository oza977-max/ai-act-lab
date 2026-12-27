# Licence and provenance criteria for the bake-off

**Status:** version 1, approved by the owner on 2026-12-26. Written before any scored
bake-off run (requirement BO-5, test TC-BO-5-01). One partial exception to BO-5's
wording, disclosed here: Qwen3.5-0.8B was scored in October in a practice run on a
public benchmark (right risk tier on 5 of 20 untrained and 16 of 20 after a practice fine-tune;
`notebook/2026-10-27-01.md`). That run used different cases and decides nothing in the
bake-off. The other four candidates have answered one load-test case each
(`build/handovers/P4-C00.md`), which says nothing about accuracy. No bake-off score
existed when these rules were written, and the commit that adds this file must come
before any commit with bake-off results. Not legal advice.

## Who the criteria are for

A European compliance audience: a team in a bank, an insurer or another regulated firm
that wants to reuse this project's approach, plus the readers of this public repository.
The intended use is a **first-pass triage aid**: the model gives a tier, an article and
a reason, or "needs human review", and a person makes every decision. The model
classifies AI systems; it never decides anything about an individual.

Not assessed here: the developers' own duties as providers of general-purpose AI models
under the AI Act (such as the public summary of training content and the copyright
policy). These criteria cover what a firm adopting the model agrees to and can verify.

## The criteria

| # | Criterion | Weight | Pass | Conditional | Fail |
|---|---|---|---|---|---|
| L1 | Commercial use | Must | Allowed, with no revenue or user threshold an ordinary firm could reach | — | Not allowed, or capped at a level an ordinary firm could reach |
| L2 | Fine-tuning and sharing | Must | A fine-tuned version may be used and shared, with no more than a copy of the licence, attribution notices and a statement of changes | Allowed, but use restrictions or naming rules pass on to the fine-tuned version | Not allowed |
| L3 | Intended use not forbidden | Must | Nothing in the licence or use policy touches a triage aid with human review | A clause is close to the intended use and is met only by keeping the human review | Forbidden |
| L4 | Stable terms | Should | The developer cannot change the terms or restrict use after adoption | — | It can |
| L5 | Provenance | Should | The developer is named and the training data is described by kind, with either the amount stated or the datasets published | — | Not described |
| L6 | Open, standard licence | Should | OSI-approved, such as Apache 2.0 or MIT | — | A custom licence |
| L7 | Legal exposure | Should | No indemnity owed to the developer merely for using or distributing the model, and no exclusive jurisdiction of courts outside the EU and EEA | — | Either is present |

Terms used: an **indemnity** is a promise to pay the developer's costs if a third
party makes a claim against it over your use; **exclusive jurisdiction** means disputes can only be
heard in the named courts; **OSI-approved** means approved as open source by the Open
Source Initiative.

**Country of the developer** is recorded for every candidate but is not a criterion
(owner decision, 2026-12-26). The AI Act excludes no country; readers can apply their
own firm's procurement rules.

## Verdicts

- **Not acceptable:** any Must criterion fails.
- **Acceptable with conditions:** no Must fails, and at least one criterion is
  conditional or a Should fails. The conditions are listed.
- **Acceptable:** every criterion passes.

The verdict sits beside the scores in the comparison; it is not a score. A candidate
that is not acceptable is still measured, so the comparison stays complete, but cannot
be chosen.

## Owner decisions taken for these criteria (2026-12-26)

- **Country:** recorded, not a criterion.
- **Gemma's changeable terms** (Google may restrict use "remotely or otherwise" that it
  "reasonably believes" breaks the terms, and may update its Prohibited Use Policy):
  acceptable with conditions.
- **Professional-practice clauses** (Llama's and Gemma's use policies forbid the
  unlicensed practice of legal or financial professions): acceptable with conditions,
  as long as the model is used as a triage aid with human review and never as advice.
- **L5:** published training datasets count in place of a stated amount.
- **L7:** indemnity and foreign exclusive jurisdiction added as a Should criterion.

## Assessment of the five candidates

Assessed from the licences, use policies and model cards listed under Sources. The
country column is general knowledge about where each developer is based; for EuroLLM it
follows from the institutions its card lists. Apache-2.0 (section 9) contains an
indemnity only for someone who chooses to offer a warranty or accept liability when
redistributing; that is voluntary, so it does not fail L7.

The table between the markers is read by `python -m lab.compare` (chunk P4-C04), which refuses a verdict that does not follow from its criteria. Allowed cell values:
`pass`, `conditional`, `fail`; verdicts: `acceptable`, `acceptable with conditions`,
`not acceptable`. Every slug in `data/models.toml` must have exactly one row; a missing
or unknown slug will be an error, so adding a candidate means adding a row here too.

<!-- licence-verdicts:start -->
| slug | licence | country | L1 | L2 | L3 | L4 | L5 | L6 | L7 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.5-0.8b | Apache-2.0 | China | pass | pass | pass | pass | fail | pass | pass | acceptable with conditions |
| llama-3.2-1b | Llama 3.2 Community License | United States | pass | conditional | conditional | fail | pass | fail | fail | acceptable with conditions |
| gemma-3-1b | Gemma Terms of Use | United States and United Kingdom | pass | conditional | conditional | fail | pass | fail | fail | acceptable with conditions |
| minicpm5-1b | Apache-2.0 | China | pass | pass | pass | pass | pass | pass | pass | acceptable |
| eurollm-1.7b-2512 | Apache-2.0 | EU-funded; developers in the EU and the UK | pass | pass | pass | pass | pass | pass | pass | acceptable |
<!-- licence-verdicts:end -->

### Conditions and reasons

- **qwen3.5-0.8b.**
  - L5 fails: the model card describes pre-training, post-training and 201 languages
    but states no data sources, amount or cutoff, and publishes no datasets.
    Condition: the adopter accepts, and records, that the training data is not
    disclosed.
  - Also noted, not a criterion: the card names the intended uses as "prototyping,
    task-specific fine-tuning, and other research or development purposes"; a firm
    planning production use should read it.
- **llama-3.2-1b.**
  - L1 passes: a separate licence from Meta is needed only if the licensee's products
    had more than 700 million monthly active users in the month before the Llama 3.2
    release date (affiliates included).
  - L2 conditional: anything shared must say "Built with Llama", a shared fine-tune's
    name must start with "Llama", a copy of the licence and a Notice file must go with
    it, and the Acceptable Use Policy should be treated as binding the fine-tuned version.
    Condition: anything shared carries the "Built with Llama" notice, the "Llama"
    name prefix, the licence copy and the Notice file, and passes on the use policy.
  - L3 conditional: the Acceptable Use Policy forbids the unlicensed practice of
    professions, including legal and financial ones, and requires disclosing known
    dangers of the AI system to end users. Condition: triage aid with human review,
    never advice, with the model's limits stated to users.
  - L4 fails: the licence has no express amendment clause, but the Acceptable Use
    Policy is incorporated by reference and says "The most recent copy of this policy
    can be found at" a Meta web address; the copy found there differs from the one in
    Meta's GitHub repository. Condition: re-check the current policy before relying on
    the model.
  - L5 passes: the model card describes publicly available online data, up to 9
    trillion tokens.
  - L6 fails: a custom licence, not OSI-approved. Condition: the adopter's legal team
    reviews the licence itself.
  - L7 fails: the licensee indemnifies Meta against third-party claims arising from
    use or distribution, and the licence is governed by California law with California
    courts. Condition: the adopter's legal team accepts the indemnity and the foreign
    courts.
  - Also noted: the policy withholds rights to Llama 3.2's multimodal models from
    EU-domiciled users; that does not apply to this text-only 1B model.
- **gemma-3-1b.** Gemma 3 is covered by the Gemma Terms of Use (listed in their
  appendix).
  - L2 conditional: the terms and the Prohibited Use Policy pass on to model
    derivatives and to anyone they are shared with. Condition: anything shared carries
    a copy of the terms, a Notice file and notices on modified files, and makes the
    use restrictions an enforceable term for recipients, and tells them so.
  - L3 conditional: the Prohibited Use Policy forbids the "illegal or unlicensed
    practice of any vocation or profession including, but not limited to, legal,
    medical, accounting, or financial professional practices", and "Making automated
    decisions in domains that affect material or individual rights or well-being (e.g.,
    finance, legal, employment, healthcare, housing, insurance, and social welfare)".
    This project's model classifies AI systems, not people, and a person decides.
    Condition: triage aid with human review, never advice, and never used to decide
    about individuals.
  - L4 fails: Google may "restrict (remotely or otherwise) usage of any of the Gemma
    Services that Google reasonably believes are in violation of this Agreement", and
    "reserves the right to update" the Prohibited Use Policy. Condition: re-check the
    current terms before relying on the model.
  - L5 passes: the model card describes web documents, code and mathematics, 2
    trillion tokens for the 1B model.
  - L6 fails: custom terms, not OSI-approved. Condition: the adopter's legal team
    reviews the terms themselves.
  - L7 fails: governed by California law, with exclusive jurisdiction of the courts of
    Santa Clara County, California. No indemnity clause was found. Condition: the
    adopter's legal team accepts the foreign courts.
- **minicpm5-1b.** Apache-2.0 on the developer's model card (the licence text is in the
  developer's GitHub repository; the Hugging Face repository has no licence file). L5
  passes on published datasets: the card links the main pre-training and supervised
  fine-tuning datasets, published on Hugging Face (the fine-tuning set needs a sign-in to
  download); it states no total pre-training amount.
- **eurollm-1.7b-2512.** Apache-2.0. L5: the base model card describes 4 trillion tokens
  of web, parallel and high-quality data.

## Sources (read 2026-12-26)

- [Llama 3.2 Community License](https://github.com/meta-llama/llama-models/blob/main/models/llama3_2/LICENSE),
  [Acceptable Use Policy](https://www.llama.com/llama3_2/use-policy) and
  [model card](https://github.com/meta-llama/llama-models/blob/main/models/llama3_2/MODEL_CARD.md);
  the use policy's copy in Meta's repository
  ([USE_POLICY.md](https://github.com/meta-llama/llama-models/blob/main/models/llama3_2/USE_POLICY.md))
  differs from the web copy, which now redirects to dev.meta.ai.
- [Gemma Terms of Use](https://ai.google.dev/gemma/terms) (last modified 1 April 2026),
  [Gemma Prohibited Use Policy](https://ai.google.dev/gemma/prohibited_use_policy)
  (last modified 21 February 2024) and the
  [Gemma 3 model card](https://ai.google.dev/gemma/docs/core/model_card_3); these
  addresses now redirect to gemma.ai.
- Model cards on Hugging Face for [Qwen3.5-0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B),
  [MiniCPM5-1B](https://huggingface.co/openbmb/MiniCPM5-1B) (licence:
  [OpenBMB MiniCPM LICENSE](https://github.com/OpenBMB/MiniCPM/blob/main/LICENSE)),
  [EuroLLM-1.7B-Instruct-2512](https://huggingface.co/utter-project/EuroLLM-1.7B-Instruct-2512)
  and its base model [EuroLLM-1.7B-2512](https://huggingface.co/utter-project/EuroLLM-1.7B-2512).
- [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) (OSI-approved).

## Change log

| Version | Date | Change |
|---|---|---|
| 1.1 | 2026-12-27 | Wording only: the note on the verdict table now says `lab.compare` is built and checks each verdict against its criteria. No rule, cell or verdict changed |
| 1 | 2026-12-26 | Approved by the owner; no change to the rules |
| draft | 2026-12-26 | First draft with the owner's decisions; revised after independent review pass 1 (L5 and L7 decided by the owner; rule wording, sources and the machine-readable table fixed) pass 2 (the earlier Qwen practice score disclosed; L2 and L7 wording; every condition listed) and pass 3 (L2 conditions for Llama and Gemma; plain-English terms) |
