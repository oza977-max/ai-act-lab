# 027 — The end-to-end check: does the whole thing work from scratch?

*27 December 2026. Phase 4, step 6 (P4-C05), the last step of slice 1.*

## The lesson before the step

Every piece of the project has its own tests, and each passed when it was built. That
does not prove the pieces work *together*, or that they work from what is committed rather
than from something left lying around in the working folder. An end-to-end check answers
that: take a fresh copy of the repository's code and data, run every entry point in the
wiring table with the chosen model, and, wherever one has a committed result, check that it
reproduces it.

It has a limit worth knowing: it runs on this Mac, with the packages already installed and
the model already downloaded. It would not notice a package missing from the install list,
or a model that can no longer be downloaded. That needs a different test, on a new machine.

What usually goes wrong: a file that only exists on the builder's laptop, a tool that was
built but never connected to anything, a document that names a file that does not exist,
or a result that cannot be reproduced. Each of these passes its own unit tests and fails
here.

## What we did

`python -m lab.closure` copies the committed repository into a scratch folder and, inside
that copy, runs nineteen steps: the test suite (all of it except the one test that checks
this report, which cannot run before the report exists); the confidentiality guard, installed
as a real commit hook and shown to refuse a planted private term; the gold-set checks and
rebuild; the prompt rebuild; a dates lookup; the blind re-check's sample and score; the practice data
rebuild and two training steps; the model's one-case smoke test; the full 100-case exam
again; a word-for-word comparison with the committed answers; the evaluation; the
comparison table; a check that no committed file changed; an audit of the wiring table;
and a check that every build step has a complete entry in this textbook. Where a tool
writes a committed file (the gold set, the prompt, the practice data, the comparison table),
that file is deleted from the copy first, so the tool has to write it again, byte for byte.
It writes
[results/end-to-end/report.md](../../results/end-to-end/report.md).

## What happened

Every one of the 19 steps passed, in about 8.5 minutes. The fresh exam gave all 100 of
Qwen's answers word for word the same as your bake-off run, so every score matched too
(still 0 of 100 tier correct: this is the untrained model). All 14 rows of the wiring
table were exercised by a step that passed, and all 21 build steps have a complete entry
in this textbook.

## What went wrong and how it was caught

Building the check found problems in the project, and the independent reviews found
problems in the check itself:

- **Four textbook entries were incomplete.** Entries 023 to 026 had check questions, but
  no "lesson before the step" or "what you just learned" section, which the project's own
  rules require. Both sections have now been added to each, marked as added later.
- **The wiring table named a file that never existed.** It said the practice data came
  from `scripts/prepare_benchmark.py`; the real tool is `lab.practice prepare`. The table
  is corrected and the change is logged.
- **A trial run is not the real check.** The first quick trial (3 cases) showed that the
  evaluation refuses a partial exam, as it should. The check now reports that step as
  "not run" during a trial, and a trial's report is never written where the real one goes.
- **The first version of the check could pass a tool that did nothing.** It only asked
  "did any committed file change?", and a tool that silently wrote nothing changes nothing.
  The review caught it; the four tools that write committed files now have those files
  deleted first, so they must write them again. The review also caught a wrong count in
  the report (23 "duties" that included a note and a source line; the real count is 21),
  and that the commit guard had been tested as a script, never as an installed hook.

## What you just learned

- Unit tests prove each piece; an end-to-end check from a fresh copy proves the pieces
  work together from what is committed (on this Mac, with what is already installed).
- A check must not pass when a tool silently does nothing: the four tools that write
  committed files have those files deleted first, so they must come back byte for byte.
- Reproducing a committed result exactly is possible here because the exam uses greedy
  decoding: the same model, prompt and settings give the same words.
- A check that reads the project's own rules (the wiring table, the textbook) catches
  drift that nobody would notice by reading.

## Check questions

1. Why run the check on a fresh copy of the repository rather than in the working folder?
2. The fresh exam gave the same answers word for word. What made that possible, and what
   would you suspect if one answer had changed?
3. Why is a 3-case trial not allowed to write the real report?
