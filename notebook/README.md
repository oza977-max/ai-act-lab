# Lab notebook

One file per training run, named `YYYY-MM-DD-NN.md`. Each entry answers four
questions in plain English:

1. What did I change since the last run?
2. What did I expect to happen?
3. What actually happened? Numbers as measured, including failures.
4. What will I try next, and why?

The notebook is the skill. The model is a by-product.

## Memory tests and runs

A memory test or training run starts only after you write its entry. The entry begins
with exactly these three lines, then your prediction in your own words:

```
memory-test: 01
change: none
## Prediction
```

Use the next number for each new attempt (`memory-test: 02`, and so on) and say in
`change:` what is different from the last one. The command adds a "Result" section
under your prediction when it finishes. How to read the result:
`docs/learning/033-reading-a-training-run.md`.

An early look (D-S2-28) works the same way, with the number of examples as its number:
`early-look: 100` or `early-look: 200`, then `change:` and `## Prediction`. Each look is
counted once; a stopped attempt is kept as `early-look-NNN-attempt-K` and may be run again. A look with
other than two passes adds ` pP` to its header, for example `early-look: 200 p5` (D-S2-30).
