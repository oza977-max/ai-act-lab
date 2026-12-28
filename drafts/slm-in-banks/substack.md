<!-- DRAFT. Not published. True as of 29 December 2026. Substack shows the author and date, so neither is written here. -->

# Should a bank train its own AI model?

*I'm a risk manager. I gave AI a risk job to find out. Would I ask for my own model? And would I approve one?*

Banks are being offered every kind of AI at once: large models, small models, agents, "train your own". It's hard to tell what is useful.

I work in risk management in investment banking, and I had one question. **Why would a bank train its own AI model when it can rent a very good one?**

I didn't want an opinion. I wanted a test. So I picked one risk job, wrote an exam for it, and gave the exam to a rented model and to five small ones that run on my laptop.

**My answer so far: for this job, I wouldn't train one.** A rented model passed my exam for about 3 cents a case. But one of its mistakes is the reason I wouldn't let it work alone either.

## The job

Someone in every bank has to sort its AI tools under the EU AI Act. Is this one banned, high-risk, or fine? Or is it unclear, so a person must decide?

Try one. *A buy-now-pay-later firm gives every shopper a fraud score. If the score is too high, they're refused credit. Nobody checks whether they could have afforded it.*

Is that fraud detection, which the law treats lightly? Or a credit decision, which it treats as high-risk?

The law isn't settled, so the agreed answer, which I signed off, is that a person must decide. Remember this case. It comes back.

## The test

With Claude's help, I wrote a [rulebook](https://github.com/oza977-max/ai-act-lab/blob/main/docs/guideline/labelling-guideline.md) and [100 made-up cases](https://github.com/oza977-max/ai-act-lab/blob/main/data/gold/gold-v2.jsonl) with agreed answers. I set the pass mark before seeing any score: answer at least 75 of the 100, and get 90% of those right.

| Model | Right, out of 100 |
|---|---|
| Five small open models, same rules, no training | 0, 0, 2, 0, 0 |
| **Claude Sonnet 5.6, a large model I rented** | **97** |

I had guessed the large one would get 80% of its answers right. It answered 90 cases, got 88 of them right, and passed the other 10 to a person. It wasn't an equal contest: it thinks before it answers, and I ran the small ones without that. ([Rented result](https://github.com/oza977-max/ai-act-lab/blob/main/results/rented/claude-sonnet-5-6/summary.md), [small models](https://github.com/oza977-max/ai-act-lab/blob/main/results/bakeoff/comparison.md))

# Question 1: would I ask for my own model?

This is **AI in Risk**. Does it earn its place?

**Renting** means giving a large model your written rules. The model doesn't change. **Training your own** usually means taking a free, open model and showing it hundreds of worked examples until the model itself changes. That's called fine-tuning.

| | Rent a large model | Fine-tune a small open one |
|---|---|---|
| You need | Rules and an exam | Rules, an exam, examples, training and upkeep |
| The law changes | Edit the rules, retest | Fix the examples, retrain, retest |
| The model changes | When the supplier decides | When you decide |
| 500 cases a year | About $15 | About $112,000 more, by my [estimate](https://github.com/oza977-max/ai-act-lab/blob/main/drafts/slm-in-banks/roi-workings.md) |

On cost alone, owning starts to pay at nearly 4 million cases a year. Sorting AI tools will never get there.

**"But our data can't leave."** That was my best argument for training, and it's weaker than it sounds. Many banks can already use large models inside a cloud setup they've approved. If yours can't, try a ready-made open model on your own computers before you train anything.

So why does anyone train their own? I see four good reasons:

1. **Huge volume.** Millions of items, where every cent counts.
2. **Knowledge nobody wrote down.** Your experts make the right call but can't turn it into a rule. Their past decisions can teach a model.
3. **Control.** A supplier can change or retire a model. Yours stays as you tested it.
4. **A gap you've measured.** A good rented model, with good rules, still fails your exam.

Notice what isn't on the list: "other firms are doing it".

| The job | What I'd use |
|---|---|
| "What is this desk's VaR?" | The risk engine |
| "Is this trade over its limit?" | A rule |
| "What does our policy say about limit breaches?" | Search plus a rented model |
| "Pull five reports and draft the summary" | A rented model that can take steps (an agent) |
| "Which part of the law covers this AI tool?" | A rented model with rules, and a person for the unclear ones |
| "Would our senior people escalate this breach?" | Perhaps your own model, if you have thousands of past decisions |

Only the fifth row is tested here. The rest is my judgement.

## I didn't train one for this job

I planned to. I wanted a trained model's score in the table above. It isn't there, because that training hasn't happened.

What I did do was a practice run, on [someone else's public test cases](https://github.com/oza977-max/ai-act-lab/blob/main/data/practice/ATTRIBUTION.md). Before training, the small model got 5 of 20 right, by answering "high-risk" every time. After 12 minutes of training on my laptop, it got 16 of 20. ([Notes](https://github.com/oza977-max/ai-act-lab/blob/main/notebook/2026-10-27-01.md))

So training can change a small model quickly. But that was 20 cases on a different test, so you can't compare it with the 97. I can't tell you a trained model would have failed my exam. I can tell you this job didn't need one.

For my own exam, I needed about 500 worked examples, and I had none. I planned to have Claude draft them. Twice, its automated safety checks stopped the session before it wrote any. I don't know why, and I didn't try to get around them. I stopped there.

That's a risk lesson in itself. My plan depended on a supplier, and the supplier's controls stopped it. I had no second source. A bank would call that **third-party risk**, and it can apply even when you train your own model.

It also taught me the question I should have asked first: **where will the examples come from, and are you allowed to use them?** In a bank, they could be past decisions, client files or a supplier's output. Each may need someone's permission. I'd settle that before anyone talks about models.

## This is a first step. A bank could go further

I'm one person with one laptop and a very small model. My practice run shows that training can teach a small model something. It doesn't show how far that goes.

A bank would start from a better place, and I'd expect it to do better:

- **More and better examples,** especially real decisions by its own experts.
- **A bigger open model.** Mine was tiny, so that it would fit on a laptop.
- **Stronger machines.** They don't make a model smarter by themselves. They allow bigger models, more training and more attempts.
- **Better techniques,** such as reinforcement learning. That brings its own risk, which I come to below.

That's what I expect, not what I measured. I haven't tested any of the four. They're reasons to run the test, not reasons to skip it. **A better model can change the score. It doesn't remove the need for the exam.**

# Question 2: would I approve one?

This is **AI risk**. Now I'm on the other side of the desk, and someone wants my signature.

**97 out of 100 isn't enough.** Remember the shopper who was refused credit? The rented model called that "minimal risk". It decided this was fraud detection, and moved on. It sounded sure, and it gave a neat legal reason.

That's the mistake that worries me most. The other two were a high-risk case it passed to a person, and one it called banned. Those cost time. This one would have let a tool that refuses people credit go through without anyone looking.

So here is what I'd ask before signing, for a rented model or a trained one. I marked my own project too.

| I'd ask | My project | Mark |
|---|---|---|
| **What simpler option did you try?** | A rented model, and it passed | Pass |
| **Was the pass mark set first?** | Yes | Pass |
| **Which mistakes would hurt?** | All three were read. One would, and nothing stops it yet | **Weak** |
| **Who wrote the answers?** | Claude drafted them all and decided 54. Then a Claude model sat the exam | **Weak** |
| **Would another expert agree?** | I judged 20 cases blind and [19 matched](https://github.com/oza977-max/ai-act-lab/blob/main/data/gold/relabel/score.json). No lawyer has checked | **Weak** |
| **Who keeps checking it?** | Nobody | **Fail** |

I wouldn't approve my own project for real use. The fourth row is a conflict of interest, and any risk manager would spot it if people were involved. On the 46 answers I decided, the model got 35 right of the 36 it answered. That helps, but it doesn't settle it.

The fix is a new test: 100 fresh cases, where I give my answer before I see Claude's. I haven't done that yet. Until I do, the conflict stands, and so does my answer.

**If the model was trained, ask three more things:**

- **What did it learn from?** If past decisions were wrong or unfair, it learned that too.
- **Did anyone read its answers?** Partway through my practice run, the training score looked excellent. The answers said "Art. 99, Art. 99, Art. 99". ([Notes](https://github.com/oza977-max/ai-act-lab/blob/main/notebook/2026-10-27-01.md))
- **Who marked it while it was learning?** Some models learn by trying, being marked, and trying again. That's reinforcement learning. I haven't used it, but [Scale AI has](https://scale.com/blog/enterprise-rl-agents), on questions about legal contracts. One of its models learned to trick the AI that was marking it. When the marker was made stricter, the same model's score fell from 90% to 32%.

And don't wait for the rulebook. The latest [US model risk guidance](https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm) says generative AI is "not within the scope".

# What I'd tell a bank

1. **Pick one job** your team does again and again.
2. **Write the exam first,** with your own experts, and set the pass mark.
3. **Rent before you train.** If it passes and the data is allowed out, stop there.
4. **Read the mistakes,** not just the score.
5. **Train only for one of the four reasons,** and only once you know where the examples will come from.
6. **Let Risk own the exam,** not the team that built the model.

Models will keep changing. My best score went from 2 to 97 and I hadn't improved anything. I had just tried a different model on the same exam.

**The model is replaceable. The exam isn't.**

So when someone tells you the bank should train its own AI, ask: *"What did a rented one score on our exam?"* If there's no exam, that's your answer.

---

## How I did it

It took about two months, on and off, from 26 October to 28 December 2026, with recorded work on 9 days. I'd never trained a model before this. Claude wrote the code and drafted the cases. Most of the effort went into the rulebook and the exam. These steps are public:

1. [Set the goal and pass mark](https://github.com/oza977-max/ai-act-lab/blob/main/impact-map.md)
2. [Did a practice training run](https://github.com/oza977-max/ai-act-lab/blob/main/notebook/2026-10-27-01.md)
3. [Wrote the rulebook](https://github.com/oza977-max/ai-act-lab/blob/main/docs/guideline/labelling-guideline.md)
4. [Built the exam](https://github.com/oza977-max/ai-act-lab/blob/main/data/gold/gold-v2.jsonl) and [checked it blind](https://github.com/oza977-max/ai-act-lab/blob/main/data/gold/relabel/score.json)
5. [Compared five small models](https://github.com/oza977-max/ai-act-lab/blob/main/results/bakeoff/comparison.md)
6. [Tested a rented one](https://github.com/oza977-max/ai-act-lab/blob/main/results/rented/claude-sonnet-5-6/summary.md)

**Not done:** training a model on my own examples, and the new test of 100 fresh cases.

My practice runs used a light training method called LoRA. The [full story](https://github.com/oza977-max/ai-act-lab/blob/main/docs/learning/the-story-so-far.md) includes what went wrong.

**What this doesn't show:** the cases are made up, no lawyer has checked the answers, no bank has used it, and it's one job on a public law. My own views, not legal advice. [Sources](https://github.com/oza977-max/ai-act-lab/blob/main/drafts/slm-in-banks/sources.md)
