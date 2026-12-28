# 35. Checking examples before they teach

*Phase 6, chunk P6-C01. Slice 2.*

## What we are doing, and why

Next, Claude writes 500 training examples. The model copies whatever they show, mistakes
included. So before writing any, we built a checker that decides which ones may be used.

## What it looks for

| Check | Why it matters |
|---|---|
| The answer is well formed and cites real provisions | A broken answer teaches broken answers |
| A "needs human review" answer names at least one article | Whoever picks up the case needs a starting point |
| The description is 60 to 200 words, and the line fits the size limit | The model practises on cases like the exam's |
| No dates | Dates live in the lookup table, never in the model |
| Not a near-copy of an exam case | Otherwise the exam tests memory |
| Not a near-copy of another example | Ten versions of one case teach one thing |

Each removed line is counted under one reason. If the share removed climbs from batch to batch,
the writing is getting repetitive.

## How do you spot a near-copy?

Cut each text into runs of three words. "The bank scores people" becomes "the bank scores" and
"bank scores people". Then divide the runs the two texts share by all the different runs in both.

- The same text scores 1. Two texts with nothing in common score 0.
- Change 3 words in a 120-word case and it still scores about 0.86.
- Our limit is 0.5.

The limit was saved in the project's history **before** the first example was written. Choosing
it afterwards would let us pick whichever limit kept the examples we liked.

**What it misses:** the same story retold in different words. It catches copying, not
retelling. Our final report will say so.

## Keeping the exam secret from the writer

Claude writes the examples, so Claude must not read the exam while doing it. The checker compares
them by script and reports only a case number and a score, never the text.

The same goes for the subject mix. A script looked for finance words such as "bank", "loan" and
"insurance" in the 100 exam cases and found them in **66**. The training examples must come within
10 points of that, by the same count. It is a crude count: a shop's "payment" page counts as
finance. But it is equally crude on both sides, so the comparison is fair.

## What usually goes wrong

- **Checking only the format.** A neat example can still be a copy.
- **Quietly dropping bad lines.** Here every line written is either kept or removed for a stated
  reason, and the two always add up. A rejected line stays in the file; its replacement is a new
  line with a new number.
- **Peeking.** If the writer sees the exam, a good score proves nothing.

## What you just learned

1. Why was the near-copy limit fixed before the first example was written?
2. An example retells an exam case in completely different words. Will the checker catch it?
3. Why does the checker report a case number instead of showing the exam case?

<details><summary>Answers</summary>

1. So nobody could choose a limit that suited examples already written.
2. No. It compares runs of three words, so it catches copying, not retelling.
3. Claude writes the examples and must not see the exam. Showing the text would leak it.

</details>

---

*Developed using the Grounded Vibe Methodology*
