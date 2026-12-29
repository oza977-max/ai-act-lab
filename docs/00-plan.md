# AI Act Lab: why, what, and the plan

Started 2026-10-26. Written from the research session that started the project.

## Why this project

The skill worth learning is not pretraining a model from scratch. That is a cluster
job and will stay one. The skill is shaping an existing small open model with your
own data, proving it got better, and shipping it to run locally. That craft is mostly
data and evaluation. It suits an owner who works by specifying, reviewing and
measuring.

The domain is the EU AI Act, because it is the most pressing AI regulation today and
it is the owner's own field.

## What we are building

An **EU AI Act triage model**.

Input: a plain-English description of an AI system and how it is used.

Output: a structured record with

- risk tier: prohibited, high-risk, transparency-only (Article 50), minimal, or
  needs human review
- the Annex III category when high-risk
- the article relied on
- a one-sentence reason

A small, maintained lookup table then attaches the current dates and duties for that
tier. The table is deterministic and reviewed by a human.

## The design decision that matters most

**The model learns judgement and output format. It must not learn dates, deadlines
or obligation lists.**

Reason: the Digital Omnibus on AI changed the dates in July 2026 and they will change
again. A model trained on the 2024 text would recite wrong dates with full
confidence. Every source read on legal and regulatory models agreed: facts through
lookup, behaviour through fine-tuning.

## The Act as of 2026-10-26

- Regulation (EU) 2024/1689, amended by Regulation (EU) 2026/1744, the Digital
  Omnibus on AI, in force since 27 July 2026.
- Annex III high-risk duties apply from 2 December 2027.
- Annex I high-risk duties apply from 2 August 2028.
- Two new Article 5 prohibitions, on non-consensual intimate imagery and on child
  sexual abuse material, apply from 2 December 2026.
- Prohibitions, AI literacy, general-purpose model rules and Article 50 transparency
  already apply.
- Article 50(2) grace period for generative systems already on the market: until
  2 December 2026.

These belong in the lookup table, each with a source link and a "last checked" date.

## Hardware and model

Apple M2, 8 GB memory. Figures below are from a comparable Mac MLX LoRA project, not
measured here yet.

| Model | Peak memory while training | Time per run |
|---|---|---|
| Qwen3.5-0.8B, 4-bit | 3.9 GB | about 15 min |
| Qwen3.5-2B, 4-bit | 5.9 GB | about 8 min |
| Qwen3.5-4B, 4-bit | 11.1 GB | does not fit |

Baseline: Qwen3.5-0.8B, 4-bit, LoRA through `mlx-lm`. Stretch: 2B with batch size 1
and gradient checkpointing. The Qwen3.5 small models are Apache 2.0 licensed.

## Data

- About 2,000 case descriptions written by a teacher model from the Act's text, each
  with tier, Annex category, article and reason.
- 100 cases hand-checked by the owner as the gold set. Hand-labelling effort goes to
  the hard boundary: Annex III high-risk versus Article 50 transparency-only.
- A judge pass filters the rest. Train, validation and test split. The test set is
  touched once, at the end.
- "Needs human review" is a first-class label.
- Precedent: a community classifier on Hugging Face reached 92% accuracy on about
  1,500 examples with five labels including "review". We aim to match it and add
  citations and reasons.
- Nothing from any employer. Public regulation text and freshly written cases only.

## Measurement

- Tier accuracy on the test set.
- Annex III category accuracy on high-risk cases.
- Citation validity: the cited article exists and is the right one, checked against
  a fixed citation table.
- Review behaviour: how often the model says "review" when the gold set says it
  should, and how often it does not.
- Baselines: untuned Qwen3.5-0.8B, 2B and 4B given the same prompt, so the gain
  from fine-tuning is visible.
- Validation loss alone is not trusted. The comparable project found it misleading.

## Shipping

Merge the adapters into the base model, convert to GGUF with the llama.cpp converter
(MLX's own GGUF export does not cover Qwen), load into Ollama with a short Modelfile,
wrap in a small local page that attaches the lookup table to the model's output. To
be verified when reached.

## How we work

- GVM pipeline, one phase at a time: init, impact map, requirements, test cases,
  tech spec, build. The owner reviews between phases.
- Every training run gets a lab-notebook entry in `notebook/`.
- Honesty: a 0.8B model is not a lawyer. The win is a triage assistant that is right
  about nine times in ten on clean descriptions, hands the rest to a human, and runs
  with no data leaving the laptop.

## Decisions log

- 2026-10-26: no toy-GPT warm-up; start with the real task.
- 2026-10-26: LoRA fine-tune, not retrieval-only and not full fine-tune.
- 2026-10-26: dates and duties in a lookup table, never in the weights.
- 2026-10-26: repo made public by the owner the same day it was created.
- 2026-10-26: learn as you build. The owner is fine-tuning for the first time, so
  every step teaches just in time and the owner makes the learning-bearing
  decisions. Full rule in `CLAUDE.md`.
- 2026-10-26: expert roster approved (22 entries) and impact map approved: G-1 at least 90% right
  on answered cases with at least 75% answered; G-2 the owner runs and writes up three cycles.
  Target date 16 November 2026.
- 2026-10-26: slice-1 requirements approved. Six labels plus an Article 50 flag; 100 gold cases,
  boundary-weighted, drafted by Claude and judged by the owner; blind re-label of 20.
- 2026-10-26: bake-off candidates Qwen3.5-0.8B, Llama 3.2 1B Instruct, Gemma 3 1B and
  EuroLLM-1.7B-Instruct (EU-funded, Apache 2.0); OLMo 2 1B optional. The owner chooses after
  seeing measured results.
- 2026-10-26: the gold set is for the bake-off and development; a separate final test set is
  written later and touched once.
- 2026-10-26: design review 001: 14 themes, all fixed; verdict build from this. Thinking modes off
  for every bake-off model; a private, never-committed name list feeds the pre-commit guard.
- 2026-12-26 (D-BO-1): MiniCPM5-1B added as a fifth bake-off candidate. The newer models
  checked alongside it did not meet the same rules: Gemma 4 E2B (5.1B parameters, licence tag
  mismatch), MiniCPM5-2B and LFM2.5-2.6B (over 2B), LFM3-1.7B (ships code files),
  LFM2.5-1.2B (licence limits commercial use by larger firms).
- 2026-12-26 (D-BO-2): EuroLLM converted to 4 bits on this Mac from the developer's own release,
  not taken from an unknown uploader; the newer release EuroLLM-1.7B-Instruct-2512 is used,
  because the original requires a signed-in account.
- 2026-12-26 (D-BO-3): OLMo 2 1B (BO-8) declined: its only 4-bit MLX builds were partial or
  made from the base model.
- 2026-12-26 (D-BO-4): the owner read and accepted the Llama 3.2 and Gemma terms for this
  project; anything shared that is built on Llama must say "Built with Llama".
- 2026-12-27 (D-BO-5): **base model: Qwen3.5-0.8B**, chosen by the owner ("Choose Qwen now")
  after the [comparison](../results/bakeoff/comparison.md) and Claude's
  [recommendation](../results/bakeoff/recommendation.md) were presented, and after asking
  who makes MiniCPM5-1B and what switching would take. The two leading reasons, from the recommendation:
  it is the only candidate shown to train on this Mac (a short memory test before the
  October practice run peaked at 6.4 GB with 8 layers, batch size 1, gradient
  checkpointing), and it already writes the record's shape (96 of 100 closed nine-field
  records, though only 1 valid). No candidate scored above 2 of 100 untrained, so tier
  accuracy did not decide it. The trade-off: MiniCPM5-1B passes every licence rule and
  publishes its training data; Qwen fails L5 (training data not disclosed), and that
  condition is recorded with this choice. Fallbacks named in the recommendation:
  MiniCPM5-1B (needs a training memory test first; Claude's later estimate adds making the
  training tool model-neutral) and the 2B stretch model (needs the exam run first).
- 2026-12-27 (D-S2-1): **slice 2 is "train and measure"**: training examples, training runs,
  a fresh held-out test set and the before-and-after score. Shipping (the Ollama export, the
  local triage page, the model card) moves to slice 3. Chosen by the owner from three options.
- 2026-12-27 (D-S2-2): **Claude writes the training examples in the chat**, in batches. Each
  must pass the record rules, a leakage check compares them with the gold set, and the owner
  spot-checks a sample. This replaces the planned judge model from a different family: the
  local candidates scored near 0 untrained, so none could judge. Chosen by the owner over a
  paid API (cost, an API key, prompts sent outside) and a local model (could not write a
  valid record).
- 2026-12-27 (D-S2-3): **start with 500 training examples**, train and measure, and grow
  toward the planned 2,000 only if the score shows data is the bottleneck. Claude's estimate:
  3 to 4 hours of writing over several sessions, plus about 30 minutes of the owner's
  spot-checks. Chosen by the owner over 1,000 and 2,000 first.
- 2026-12-27 (D-S2-4): **the held-out test set is 100 new cases** with the gold set's spread
  and rulebook. Claude drafts; the owner judges every hard case (as D-GS-2); it is used once,
  at the end, to measure goal G-1. Claude's estimate: 3 to 5 hours of the owner's time over
  a week. Chosen by the owner over 50 cases (intervals too wide to show 90%) and deciding later.
- 2026-12-27 (D-S2-5): **the training examples lean to the hard lines**: every label has at
  least 20, about 15% are needs-human-review, a third sit on a boundary. Chosen over copying the
  gold spread and over equal counts per label.
- 2026-12-27 (D-S2-6): **the owner checks 10 random examples per batch of 100**; 2 or more wrong
  means the whole batch is rewritten and checked again. Chosen over 5 per batch and over checking
  every hard case.
- 2026-12-27 (D-S2-7): **the examples are broad, with finance well covered**, about as much as the
  exam. Chosen over mostly finance and over equal counts per sector.
- 2026-12-27 (D-S2-8): **at most 4 training runs** before the final test: three learning rates,
  then one follow-up. Chosen over 2 and 8.
- 2026-12-27 (D-S2-9): **the adapter for the final test is chosen by a rule fixed now**: among
  saved copies answering at least 75% of gold cases, the most accurate on the cases it answers.
  Chosen over highest tier accuracy and over choosing after seeing the results.
- 2026-12-27 (D-S2-10): **the test cases are drafted after the training set is frozen**, in a
  separate session. Chosen over drafting them first and over alternating.
- 2026-12-27 (D-S2-11): **if the final test misses G-1, the result is published as measured**,
  and any retry is judged on another fresh test set. Chosen over one flagged retry on the same
  cases and over deciding later.
- 2026-12-27 (D-S2-12): **a G-1 target is "met" when the measured value reaches it**, and "met,
  not proven" when its interval also dips below. Chosen over requiring the whole interval and
  over the measured value with no qualifier.
- 2026-12-27 (D-S2-13): **the owner starts every training run** from the given command. Chosen
  over running only the first and over Claude running them all.
- 2026-12-27 (D-S2-14): **no untrained 2B baseline in slice 2**; it moves to the 2B stretch.
- 2026-12-27 (D-S2-15): **the finance share is measured, not guessed**: a keyword script tags the
  gold cases by sector, so Claude never reads them, and the examples match its finance share
  within 10 points.
- 2026-12-27 (D-S2-16): **the impact map's training-set line (D-11) is updated** to match D-S2-2
  and D-S2-3.
- 2026-12-27 (D-S2-17): **learning rates 5e-5, 1e-4 and 2e-4** for runs 1 to 3, centred on the
  practice run's 1e-4. Chosen over a wider spread and over leaning faster.
- 2026-12-27 (D-S2-18): **2 epochs (900 steps)** per run, copies at 300, 600 and 900. Chosen over
  1 and 3 epochs.
- 2026-12-27 (D-S2-19): **LoRA rank 8, scale 20**, as in the practice run. Chosen over rank 16.
- 2026-12-27 (D-S2-20): **if the full-prompt training lines do not fit in memory**, train fewer
  layers (8, then 4); if still too big, the owner is offered a shorter exam prompt, used for both
  training and the exam, with the untrained model re-scored on it.
- 2026-12-28 (D-S2-21): **training uses a training step of our own.** It reads the fixed exam
  instructions without learning from them, then learns from the case and the answer. The design
  review found that the standard trainer cannot fit 5,000-token lines in 8 GB (the model's
  recurrent layers keep a large state per token) and would take about 12.5 hours a run. Chosen
  over training with short instructions (which would break "trained equals measured") and over
  cutting the exam prompt about tenfold. The memory fallback becomes 8, 4, then 1 layer before
  any shorter prompt; a shorter prompt would be reported against both baselines. A spike in the
  first build chunk proves the approach before anything depends on it.
- 2026-12-28 (D-S2-22): **training starts with 6 layers, then 4, then 1.** The P5-C01 spike
  proved the training step works (the learning signal matches an independent calculation to 4
  parts in a million) but 8 trained layers do not fit: the watchdog stopped them at 6.56 GB.
  At full length, 6 layers peaked at 5.31 GB and 4 layers at 4.45 GB, about 5.8 seconds a step (rerun with the exam's v3 prompt).
  Chosen over going straight to 4 (more margin, less capacity) and over searching for more
  savings to keep 8 (uncertain, would delay the build). The memory test on the real lines
  confirms 6 or drops to 4 before run 1.
- 2026-12-28 (D-S2-23): **finish sooner with the same evidence.** The owner kept the full plan (500
  examples, 4 runs, 100 test cases) over a smaller one, and approved three changes. First, the
  layers that are not trained read the fixed exam instructions once, not at every step. A practice
  step fell from about 5.4 to about 2.5 seconds, doing the same
  calculation (results differ only by rounding).
- 2026-12-28 (D-S2-24): **runs 1 to 3 can start with one command.** The owner writes all three
  predictions first. Each run is trained and scored before the next, and the queue stops at the
  first run that fails. Run 4 is still chosen after reading the first three.
- 2026-12-28 (D-S2-25): **the owner judges test cases on a page, one at a time.** Claude's suggested
  answer stays hidden until the owner has answered, so it cannot sway the first judgement.
- 2026-12-28 (D-S2-26): **a rented large model sits the same exam.** Asked for by the owner, so the
  project can say whether training was needed at all. Google's Gemini 3.8 Flash, on its free tier;
  a paid top model only if the free one does badly, and then both scores are reported. Claude is
  excluded because it drafted the exam. This differs from D-S2-2, which declined a paid service for
  writing examples: here nothing is trained, and only fictional, already public cases are sent.
  It runs at its default thinking level (proposed by Claude). The owner also decided that both models
  sit the sealed test: the rented one once, after the trained model has been scored.
- 2026-12-28 (D-S2-27): **the rented large model is Claude Sonnet 5.6, not Gemini.** The owner did not
  want to create an access key, and Sonnet runs on the sign-in of the owner's Claude subscription.
  This reverses the part of D-S2-26 that left Claude out. Claude drafted the exam and decided 54 of
  its 100 answers, so the score may flatter Sonnet. The owner accepts this for a small-against-large
  comparison. Each case gets a new conversation with no memory, tools or files; the result is also
  given for the owner's 46 answers alone; and in the final test the owner judges every case before
  seeing a draft. Decided before any exam case was sent. The pass mark is unchanged.
- 2026-12-29 (D-S2-28): **an early look before the full set.** The owner asked to see whether
  training helps before all 500 examples exist. The model is trained twice: once on batch 1 (100
  examples) and once on batches 1 and 2 (200). Both use the same settings (rate 1e-4, 6 layers, seed
  2612, two passes, no validation), and only each run's final copy sits the exam. Both scores are
  reported, and "more examples helped" is claimed only if the gap is clear (more than about 10 to 15
  points). These are not runs 1 to 4: the full plan continues afterwards. The owner's predictions are
  committed first (R2-LG-2).
- 2026-12-29 (D-S2-29): **what counts as too close to the exam.** A check by meaning found training
  examples that retold exam cases. The owner chose to replace them, and set the bar: an example must
  not be a *close retelling* of an exam case. Sharing a rule and its deciding facts in a different
  setting is allowed, because the examples must teach the rules the exam tests. Every batch and the
  final test set get this check, and exam scores are also reported on the cases with no
  same-deciding-facts neighbour.
- 2026-12-29 (D-S2-30): **one more early look: more passes.** The first two looks scored 46 (100
  examples) and 45 (200): no clear gain from more examples, with the training loss still falling.
  The owner chose Claude's recommendation: the same 200 examples read 5 times instead of 2, one
  change only, with a prediction first (45 to 55). If the score does not clearly rise, the next
  lever is more trained layers, after a memory test. Either way the full plan (500 examples, four
  runs, sealed test) continues after.

## Sources

- [mlx-lm LoRA guide](https://github.com/ml-explore/mlx-lm/blob/main/mlx_lm/LORA.md)
- [Mac MLX LoRA benchmark project](https://github.com/sciences44/mlx-lora-finetune)
- [Small-model tunability benchmark](https://www.distillabs.ai/blog/we-benchmarked-12-small-language-models-across-8-tasks-to-find-the-best-base-model-for-fine-tuning/)
- [Qwen3.5 small models](https://artificialanalysis.ai/articles/qwen3-5-small-models)
- [EU AI Act risk classifier on Hugging Face](https://huggingface.co/Samika16/ferendis-risk-classifier)
- [Digital Omnibus on AI, AI Act Explorer](https://artificialintelligenceact.eu/ai-act-explorer/digital-omnibus/)
- [Gibson Dunn on the Omnibus](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/)
- [Ollama import docs](https://docs.ollama.com/import)
- [Fine-tuning versus retrieval](https://www.thenile.dev/blog/fine-tuning-or-rag)
- [Synthetic training data guide](https://blog.premai.io/how-to-generate-synthetic-training-data-for-llm-fine-tuning-2026-guide)
