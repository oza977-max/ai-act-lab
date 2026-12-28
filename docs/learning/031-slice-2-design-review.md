# 031 — The slice 2 design review: the plan that would not have fitted

*27 and 28 December 2026. Design review of the slice 2 specs, before any slice 2 code.*

## The lesson before the step

A design review is cheap insurance. Independent reviewers try to break the plan while it is still
on paper, where a fix costs an edit, not a lost week of training. Each reviewer looks for one kind
of flaw only, because a reader hunting for everything at once tends to stop after the first
problem it finds.

Six reviewers ran side by side:

- **Coverage:** does every requirement have a design?
- **Data shapes:** do the files passed between tools match on both sides?
- **Structure:** does it hold together if a step crashes halfway?
- **Buildability:** can each chunk be built without guessing?
- **Security and honesty:** can the sealed test set be bypassed, and can anything leak?
- **Memory and time:** will it fit and finish?

What usually goes wrong: a reviewer's confident claim turns out to be wrong. So the most serious
claims were checked by hand against the installed code before they reached you.

## What we did

The six reviewers raised 78 findings, merged into 19 themes: 4 critical, 13 important and 2
minor. You decided every one; all were fixed, none deferred.

The decision that carried the learning was **T1, memory and time**:

- **Recurrent layers.** 18 of this model's 24 layers are *recurrent*: they read text one token at
  a time, carrying a running memory forward. While learning, the training software runs them
  through a slow step-by-step loop and keeps every token's running memory, about 5 GB for one
  layer at 5,000 tokens.
- **The output step.** The step that turns the model's state into words over its whole
  vocabulary adds about 2.5 GB more.
- **Time.** At the practice run's speed, one 900-step run would take about 12.5 hours.

Our planned fallback (fewer layers, then a shorter prompt) could not close that gap.

You chose a **training step of our own**:

- The model reads the long exam instructions without learning from them. That pass is fast and
  stores nothing extra.
- It then learns only from the case and the answer, working out the output only at the answer's
  positions.
- It still sees exactly the exam's words, so "trained equals measured" holds.
- The price, stated in the final report, is that learning does not flow back through the
  instruction words.

The first build chunk is now a *spike*: a small, time-boxed experiment that proves this works
before anything depends on it.

The other fixes, in short:

- **The memory stop.** The training software's progress lines never report memory, so we run
  our own small wrapper with a watchdog.
- **The sealed test set.** It is now recognised by its content, so copying or renaming the file
  does not unseal it.
- **The final test.** Each test set allows exactly one untrained and one trained scoring, ever.
- **The selection rule** is stamped into every score, so it cannot be quietly edited after the
  numbers are seen.
- **A second memory test** on the real training lines gates run 1.
- **A dress rehearsal** of the once-only final test runs on a copy of the gold set.

## What went wrong and how it was caught

The slice 2 plan rested on an assumption nobody had checked: that the October practice run's
memory behaviour would carry over to lines ten times longer. The memory-and-time reviewer read
the training software's source and did the arithmetic. Claude then confirmed three of the claims
in the code itself:

- the step-by-step loop in training mode;
- no memory figure in the progress lines;
- the way copies are saved.

If we had started building, the first real run would have crashed or taken half a day, after
days of writing examples.

## What you just learned

- A design review finds the assumption nobody checked. Here it was the biggest risk in the slice.
- Review claims are checked against the real code before acting on them.
- A spike is a small experiment that answers the riskiest question first and stops the work if
  the answer is no.
- A shortcut, like not learning through the instructions, is fine if it is chosen openly and
  stated in the result.

## Check questions

1. Why does a 5,000-token example need so much more memory than a 400-token one in this model?
2. What does our own training step give up, and why does the result stay honest?
3. Why is the first build chunk a spike rather than the example-checking tools?
