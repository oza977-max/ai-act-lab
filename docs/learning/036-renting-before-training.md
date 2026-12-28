# 36. Renting before training

*Phase 5, chunk P5-C03. Slice 2.*

## What we are doing, and why

We want to train a small model. A fair reader will ask: why not just rent a big one? So we give
the same 100-case exam to a rented large model, Google's Gemini 3.8 Flash.

This is called a **baseline**: a simple alternative, measured first, that your own work has to
beat or justify itself against. If renting does the job, training needs another reason, such as
keeping data on your own machine or cost at high volume.

## What "renting" means

| | Our small model | The rented model |
|---|---|---|
| Where it runs | On this laptop | On Google's computers |
| What leaves the laptop | Nothing | Every case we ask about |
| Can it change under us? | No, we hold a fixed copy | Yes, the provider can update it |
| Price | Electricity | Per piece of a word (a "token"), its thinking included; or free with conditions |

The free version has a condition: the provider may use what you send, and people may read it.
That is fine for our cases, which are made up and already public. It would not be fine for a
bank's real data.

## Why not Claude?

Claude drafted the exam's answers. Marking its own homework would flatter it, so it is left out.

## A fair test that is not an identical one

The prompt, the cases and the marking are the same. Some things cannot be the same, so the result
lists them:

- The rented model thinks before it answers, and that cannot be switched off.
- It ignores the "temperature" setting, which we use to make answers repeatable.
- It gets more room to write, or its thinking would use up the space for the answer.

## The rule came first

Before any score, we wrote down what would count as good enough: right on at least 90% of the cases
it answers, and answering at least 75% of all 100. Those are the same bars our own model must meet.
Setting them afterwards would let us call any score a win.

## One try per case

If the model gives a bad answer, that answer stands. The tool asks again only when no answer came
back at all, such as a busy line. Otherwise we could keep asking until it looked good.

## Looking after the key

An access key is like a bank card for the service: whoever has it can use your account. You paste
it where nothing shows on screen. The tool sends it only to Google and never saves it.

## What usually goes wrong

- **Forgetting the baseline.** Months of training, then someone asks if a rented model does it already.
- **Blaming "large models" for one model's score.** If this one fails, only this one has failed.
- **Leaking the key** by pasting it into a chat, a file or a public repository.

## What you just learned

1. Why test a rented model before training your own?
2. The rented model gives a nonsense answer to case 12. Do we ask it again?
3. It scores 70%. Can we say large models can't do this task?

---

*Developed using the Grounded Vibe Methodology*
