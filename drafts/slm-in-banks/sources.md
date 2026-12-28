# Sources

Read on 2026-12-28 unless noted. "Read" means the original page or document, not a summary.

## Used in the paper

| Source | Used for | Checked |
|---|---|---|
| [Fed SR 26-2, Revised Guidance on Model Risk Management](https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm), 17 April 2026 | Generative AI is "not within the scope" (footnote 3 of the attachment) | Letter and full attachment read. The same footnote keeps non-generative AI models in scope, and the guidance says it sets no enforceable standards |
| [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing), [OpenAI](https://developers.openai.com/api/docs/pricing) and [Google](https://aistudio.google.com/docs/pricing) list prices | The estimate table in the cost workings. The paper uses the measured cost | Pages read. See the cost workings |
| US Bureau of Labor Statistics: [financial risk specialists](https://www.bls.gov/ooh/business-and-financial/financial-analysts.htm), [data scientists](https://www.bls.gov/ooh/math/data-scientists.htm), [share of staff cost that is pay](https://www.bls.gov/news.release/ecec.nr0.htm) | The $112,000 estimate | Pages read |
| [Scale AI, enterprise RL agents](https://scale.com/blog/enterprise-rl-agents), 7 November 2025 | A trained model tricked the AI marking it; 90% became 32% with a stricter marker | Checked twice through a page-reading tool, not in full by a person. A vendor's own post. The same saved copy of one 4B model was marked twice, the second time with a new marking prompt; the post names "judge hacking". It does not prove 32% is the true score, and 90% is not the project's headline result (83.6%) |
| [AI Act Evaluation Benchmark](https://arxiv.org/abs/2603.09435), Athanasios Davvetas, Michael Papademas, Xenia Ziouvelou and Vangelis Karkaletsis. Scenario data under CC BY 4.0, [from GitHub](https://github.com/davidath/ai-act-evaluation-benchmark) | The practice run. This project shortened the scenarios and changed their format | Credit taken from `data/practice/ATTRIBUTION.md`. The authors say a language model wrote the scenarios, with partial human checks, and that legal experts still need to validate them |
| [AWS g6.xlarge on Vantage](https://instances.vantage.sh/aws/ec2/g6.xlarge) | Server cost in the $112,000 estimate | Third-party listing; AWS's own product page shows no price |

"Don't wait for the official guidance" is the author's step from that footnote, not a regulator's.

## From this project

| Claim | Where |
|---|---|
| The refused-credit case (shortened from the exam): the agreed answer, accepted by the owner, is that a person must decide because the law is unsettled; Sonnet said "minimal", citing the fraud exclusion in Annex III 5(b) | Case GC-038 in `data/gold/gold-v2.jsonl` and `results/rented/claude-sonnet-5-6/outputs.jsonl` |
| The other two mistakes: a high-risk case sent to a person (GC-063), and a high-risk case called banned (GC-066) | Same files |
| Small-model scores and correct-format counts; Gemma's 16 repeat the example | `results/bakeoff/comparison.md`, `README.md` |
| Claude Sonnet 5.6: 97 of 100; answered 90; 88 of 90 right; 35 of 36 on the owner's answers, 53 of 54 on Claude's; $3.03; the three mistakes (GC-038, GC-063, GC-066) | `results/rented/claude-sonnet-5-6/`. Recounted from `outputs.jsonl` against `gold-v2.jsonl` on 2026-12-28. All public. Two words in the reason given for GC-056 are withheld, which does not affect any score |
| The owner's guess of 80%, made before the score | `docs/learning/036-renting-before-training.md` |
| Licence rules set before any score | `docs/bakeoff/licence-criteria.md` |
| Met, close or not met: the rule, fixed before any score | `specs-002/training-and-measurement.md`, ADR-029 |
| Unequal conditions: thinking on (level medium), no temperature setting, more room to write, about 430 extra tokens added by the app | Same, ADR-029 |
| Could it have seen the exam? Training data ends October 2026; cases became public from 2026-11-07. It should not have | ADR-029, `git log -- data/gold` |
| Why Claude and not another maker's model: the owner chose not to create an access key. Changed before any case was sent; the bars did not change | ADR-029, decision D-S2-27 |
| 46 cases judged by the owner, 54 decided by the AI; almost nothing changed | `data/gold/gold-v2.jsonl` (`decided_by`, `owner_decision`), `README.md` |
| Blind check: 19 of 20 (12 of 12 the AI had decided, 7 of 8 the owner had; kappa 0.92, 95% range 0.74 to 1.00) | `README.md`, `data/gold/relabel/score.json` |
| Pass mark set before any result | `impact-map.md`, `requirements/requirements-002.md`. The full goal also needs a clear gain over the untrained model |
| Good training score, unusable answers | `notebook/2026-10-27-01.md` (step 200) |
| About 14 minutes of training: 12 plus 2.1 | `notebook/2026-10-27-01.md`, `notebook/2026-12-28-02.md`. Leaves out short memory tests |
| 64 calendar days, 9 days with commits | `git log`, 26 October to 28 December 2026. Days with commits are not hours worked |
| 59 design-review findings; 690 tests; 141 serious review findings | `README.md` (the stats block is counted by a script, 2026-12-28) |
| Step dates | `git log` |
| LoRA trains a small add-on (0.24% of the model in the practice run) | `notebook/2026-10-27-01.md` |
| Practice run: 5 of 20 right before training (it said "high-risk" for all 20), 16 of 20 after 12 minutes. Too few cases to be a measurement, and not comparable with the exam | `notebook/2026-10-27-01.md` |
| The plan for 500 examples and a new 100-case test. Neither has been done | `requirements/requirements-002.md` |
| Two sessions stopped by automated safety checks before any example was written | Reported by the project's build session on 2026-12-29. No public record yet; the cause is not known |

The decision guide marks what was tested here. Everything marked "judgement" is the author's
view, not a finding. The match between project steps and Risk terms is also the author's own.
500 cases and 4 million cases a year are round numbers chosen to show the two ends.

## Read but not used in the paper

- [PRA SS1/23](https://www.bankofengland.co.uk/prudential-regulation/publication/2023/may/model-risk-management-principles-for-banks-ss) and [OCC Bulletin 2026-13](https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-13.html): model risk texts.
- [Bank of England and FCA, AI in UK financial services 2026](https://www.bankofengland.co.uk/report/2026/artificial-intelligence-in-uk-financial-services-2026): survey of 196 firms.
- [Bucher and Martini, 2024](https://arxiv.org/abs/2406.08660) and [Valdes Gonzalez, 2026](https://arxiv.org/abs/2602.06370): small trained models against prompted large ones. Preprints, no banking data.
- News reports on JPMorgan's AI lab: secondhand, and about a different kind of model.
- [Arctic-Text2SQL-R1](https://arxiv.org/abs/2505.20315): reinforcement learning for database queries. A vendor team's preprint.

The question about where training examples come from is the author's view, drawn from this project.

That a bank could do better with more examples, a bigger model, stronger machines or better techniques is
the author's expectation. The practice run compared one model before and after one training run. It varied none of these.
