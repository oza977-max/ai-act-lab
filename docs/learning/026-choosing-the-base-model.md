# 026 — Choosing the base model when nobody passed

*27 December 2026. Phase 4, step 5 (P4-C04). You made the call.*

## The lesson before the step

*(Added on 27 December 2026: the end-to-end check found this entry had no lesson or recap section.)*

Choosing the base model is your decision. The facts (the comparison table) and Claude's
opinion (the recommendation) are kept in separate files so you can check one without taking
on the other. What usually goes wrong: picking the top score when every score is too low
to rank the models.

## What you did

You were given one comparison table and a separate recommendation, asked who makes the
alternative and what switching would cost, and then chose **Qwen3.5-0.8B** as the model we
fine-tune. The choice, and the reasons in the recommendation, are in the decisions log (D-BO-5).

## Why the table and the recommendation are separate files

The table says only what was measured. The recommendation is Claude's opinion and says so.
Keeping them apart means a reader can check the facts without taking on the opinion. The
recommendation was committed before you chose, so nobody can later rewrite it to fit the
decision.

## How to choose when every score is near zero

Untrained, the best tier score was 2 of 100, and those 2 came from copying. A score that low
cannot rank the models. So the recommendation rested on other things:

- **Can it train here at all?** Qwen is the only one measured: a short memory test in
  October peaked at 6.4 GB, on an 8 GB Mac. The others are larger, and none has been tested.
- **What kind of mistake does it make?** Qwen writes the right shape (nine fields, closed)
  with wrong content. The others mostly loop, write essays, never start a record, or (MiniCPM5)
  never close it.
- **What does the licence allow?** Qwen's licence is open (Apache 2.0). The one condition is
  that its training data is not disclosed; it is recorded with your choice. That is the
  trade-off: MiniCPM5-1B passes every licence rule and publishes its training data, but it
  has not been shown to train here.

## The comparison tool does not trust its own inputs

`lab.compare` scores every saved answer again and refuses to publish if the stored scores
differ. The first review found seven serious problems, among them ways stale or wrong
numbers could have reached the table. One example: a leftover note could have marked a model "excluded" over a real run.

The second review caught Claude using a borrowed 3.9 GB training figure when your own
memory test had measured 6.4 GB. The lesson is to look for your own measurement before
borrowing someone else's.

## Terms

- **Base model:** the ready-made model we start from. Fine-tuning adjusts it; it does not
  build a new one.
- **Fallback:** the option kept ready in case the first choice fails. Here MiniCPM5-1B (it
  would first need a memory test) or the 2B stretch model (it would first need the exam).

## What you just learned

- When scores are near zero, choose on what can be shown: whether it trains here, the kind
  of mistake it makes, and its licence.
- Committing the recommendation before the choice means any later rewrite would show in the history.
- Look for your own measurement before borrowing someone else's figure.

## Check questions

1. Why would a 2-of-100 score be a bad reason to pick a model?
2. Why was the recommendation committed before you decided?
3. What one measurement would we need before switching to MiniCPM5-1B?
