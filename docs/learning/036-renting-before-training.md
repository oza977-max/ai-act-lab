# 36. Renting before training

*Phase 5, chunk P5-C03. Slice 2.*

## What we are doing, and why

We want to train a small model. A fair reader will ask: why not just rent a big one? So we give
the same 100-case exam to a rented large model, Claude Sonnet 5.6. It is a small language model
(SLM) against a large one (LLM).

This is called a **baseline**: a simple alternative, measured first, that your own work has to
beat or justify itself against. If renting does the job, training needs another reason, such as
keeping data on your own machine or cost at high volume.

## What "renting" means

| | Our small model | The rented model |
|---|---|---|
| Where it runs | On this laptop | On its maker's computers |
| What leaves the laptop | Nothing | Every case we ask about |
| Can it change under us? | No, we hold a fixed copy | Yes, the provider can update it |
| Price | Electricity | Per piece of a word (a "token"), its thinking included; or within a subscription |

Every case we ask about leaves the laptop. That is fine for our cases, which are made up and
already public. A bank would first have to check whether its real data may go there.

## Claude wrote the exam, and Claude sits it

The first choice was Google's Gemini, because Claude drafted this exam and decided 54 of its 100
answers. Gemini needs an access key, and you chose not to make one. Sonnet runs on the Claude
sign-in you already have. The change was made and written down before any case was sent.

That leaves a **conflict of interest**: Sonnet may agree with another Claude's answers more easily
than a stranger would. Three things keep it honest:

- **A new conversation for every case,** with no memory, files or tools. It cannot look anything up.
  This removes memory of the exam. It does not remove a shared way of thinking.
- **Two scores side by side:** one on the 46 answers you decided, one on Claude's 54. A gap is a
  warning, not a measure, because the two groups differ in difficulty.
- **The final test:** there you judge every case before you see Claude's draft.

## A fair test that is not an identical one

The prompt, the cases and the marking are the same. Some things cannot be the same, so the result
lists them:

- The rented model thinks before it answers. Ours ran with thinking off.
- Its app has no "temperature" setting, which we use to make answers repeatable.
- It gets more room to write.
- Its app adds a few lines of its own to every question.

## The rule came first

Before any score, we wrote down what would count as good enough: right on at least 90% of the cases
it answers, and answering at least 75% of all 100. Those are the same bars our own model must meet.
Setting them afterwards would let us call any score a win.

## One try per case

If the model gives a bad answer, that answer stands. The tool asks again only when no answer came
back at all, such as a busy line. Otherwise we could keep asking until it looked good.

## A sign-in or a key?

An access key is like a bank card for a service: whoever has it can use your account, and it often
brings a separate bill. A sign-in uses the plan you already pay for and leaves no key to lose. The
tool also ignores any key set on the computer, and it saves no account details.

## What usually goes wrong

- **Forgetting the baseline.** Months of training, then someone asks if a rented model does it already.
- **Blaming "large models" for one model's score.** If this one fails, only this one has failed.
- **Hiding a conflict of interest.** Say it beside the score, not in a footnote.

## What you just learned

1. Why test a rented model before training your own?
2. The rented model gives a nonsense answer to case 12. Do we ask it again?
3. It scores 70%. Can we say large models can't do this task?
4. Why does a new conversation for every case not remove all the bias?

---

*Developed using the Grounded Vibe Methodology*
