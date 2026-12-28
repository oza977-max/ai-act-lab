# Cost workings

Everything behind the money figures in the paper. Prices were read on 2026-12-28.
**Assumption** means a judgement that nobody measured. Change it and redo the sum.

## 1. What one case costs on a large model

| Input | Value | Kind |
|---|---|---|
| Text in, per case | 5,000 tokens | Rounded up from this project: 4,542 tokens of instructions plus 258 of case |
| Text out, per case | 150 tokens | Rounded up from this project: about 104 |

Cost = (5,000 x input price + 150 x output price) / 1,000,000.

| Model, list price per million tokens (in / out) | One case | 500 cases | 10,000 cases |
|---|---|---|---|
| GPT-6.3 Astra, $8 / $40 | $0.046 | $23 | $460 |
| Claude Opus 5.6, $4 / $20 | $0.023 | $11.50 | $230 |
| Gemini 4 Carbon, $4 / $20 | $0.023 | $11.50 | $230 |
| Claude Sonnet 5.6 or GPT-6.2 Sol, $2 / $10 | $0.0115 | $5.75 | $115 |
| Claude Haiku 5.5 or GPT-6 Luna, $0.10 / $0.50 | $0.000575 | $0.29 | $5.75 |

**Measured, and used in the paper:** Claude Sonnet 5.6 took the 100-case exam on 2026-12-28 for
$3.03 at list price, or $0.0303 a case ("about 3 cents"; 500 cases is about $15). That is more
than the $0.0115 estimated above, mainly because its tokens were more than assumed (6,661 in and
219 out on the first case, thinking included). The app ran it on a subscription, so this is what the
same tokens would cost, with its discount for repeated text. "Nearly 4 million cases a year" is the
3.7 million in section 3. The table above is the estimate made before the test.

Not included: hidden reasoning text, which would raise the cost; each supplier's own way of
counting tokens, which can differ by 30% or so; and discounts for repeated instructions,
which would lower it. With Opus 5.6's repeat-read price on the 4,542 fixed tokens, a case
falls to about $0.006, which makes owning a model harder to justify.

## 2. What owning a model costs, over and above using a large one

Only the **extra** cost. Writing the rulebook and the exam, validating the use case and
monitoring results are needed either way, so they are left out of both sides. That favours
neither option, but it means these are not total project budgets.

| Input | Value | Kind |
|---|---|---|
| Risk specialist, median US pay | $117,330 a year | Official (BLS, May 2025) |
| Data scientist, median US pay | $120,230 a year | Official (BLS, May 2025) |
| Pay as a share of total staff cost | 70% | Official (BLS, private industry, September 2026) |
| Hours in a year | 2,080 | Convention |
| Loaded hourly cost | $80.58 risk; $82.58 data science | Calculated |
| Small GPU server (AWS g6.xlarge) | $0.8048 an hour, $7,050 a year | Third-party listing, not confirmed on AWS's own page |

US medians are probably low for a large bank in New York or London. Higher pay raises the
cost of owning a model, and also the value of each review saved.

Extra hours a year. **All assumptions:**

| Work | Risk | Data science |
|---|---|---|
| Writing and checking training examples | 160 | 0 |
| Training runs and tests | 0 | 300 |
| Hosting, security and patching | 0 | 300 |
| Extra validation of data, training and deployment | 160 | 0 |
| Two rule changes: retrain and retest | 160 | 120 |
| **Base case, 1,200 hours** | **480** | **720** |

| Scenario | Hours (risk / data science) | Servers | Extra cost a year |
|---|---|---|---|
| Lean | 100 / 200 | 1 | about $32,000 |
| **Base** | **480 / 720** | **2** | **about $112,000** |
| Heavy | 1,000 / 2,000 | 2 | about $260,000 |

## 3. Break-even on model cost alone

Cases a year = extra cost / large-model cost per case.

| Large model costs per case | Lean | Base | Heavy |
|---|---|---|---|
| $0.046 | 0.7 million | 2.4 million | 5.6 million |
| **$0.0303 (measured)** | 1.1 million | **3.7 million** | 8.6 million |
| $0.023 | 1.4 million | 4.9 million | 11.3 million |
| $0.0115 | 2.7 million | 9.8 million | 22.6 million |
| $0.000575 | 55 million | 195 million | 452 million |

This treats each extra case on your own server as free, which flatters the small model. On
the project's laptop the chosen model took 5.7 seconds a case, so one machine running all
year handles about 5.5 million. Renting the server at that speed costs about $0.0013 a case,
more than the cheapest large models, so against them it would never break even. A proper
server handling cases in batches should be much faster. That has not been measured.

## 4. Break-even on review time

| Input | Value | Kind |
|---|---|---|
| Time to review one item | 10 minutes | **Assumption** |
| Cost of one review | $13.43 | Calculated from $80.58 an hour |
| Same money in calls at $0.023 | about 584 | Calculated |

Extra reviews an own model must save each year, beyond what a large model saves:

| Scenario | Reviews | At 100,000 items a year | At 10,000 items a year |
|---|---|---|---|
| Lean | 2,355 | 2.4 in every 100 | 24 in every 100 |
| **Base** | **8,357** | **8.4 in every 100** | **84 in every 100** |
| Heavy | 19,346 | 19 in every 100 | Impossible |

For a job that comes up every working day (250 days, base case):

| Items a day (**assumption**) | A year | Extra reviews to save |
|---|---|---|
| 100 | 25,000 | 33 in every 100 |
| 400 | 100,000 | 8.4 in every 100 |

This counts time only. It gives no value to catching something a large model misses, and no
cost to missing something it would have caught. In risk work the second could outweigh the
whole table, so a saving only counts if misses do not rise.

## 5. What would change the answer

- **Data that cannot leave.** If a large model is not allowed, the comparison is with people,
  rules or a classic classifier, and this table does not apply.
- **Large-model prices.** Every fall moves break-even further away.
- **Rules that change often.** Each change adds retraining and retesting.
- **An existing platform.** A bank already hosting models would pay less than the base case.
