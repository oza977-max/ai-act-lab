# End-to-end check (slice 1, P4-C05)

Written by `python -m lab.closure`; do not edit by hand. Every step ran inside a
fresh clone of the commit below, on this Mac, with the packages already installed
in the project's environment and the model weights already downloaded. It does not
show that a new machine could install the packages or download the weights. It
is a record of this commit: later commits are not covered until it is run again.

- Commit checked: `e0f64d30cefe8b9feb35161489e8ed21cc833f81`
- Date: 2026-12-27
- Model: qwen3.5-0.8b
- Mode: full exam (100 cases)
- Working folder: clean (everything checked was committed)
- Result: every step passed

| Step | Result | Seconds | Detail |
|---|---|---|---|
| clean copy | PASS | 0.6 | cloned commit e0f64d3 |
| test suite | PASS | 51.4 | 625 passed, 1 deselected in 51.06s (the test of this report is left out) |
| commit guard | PASS | 0.7 | installed the hook; a commit with a planted private term was refused |
| gold check | PASS | 0.3 | 6 review sheets pass |
| gold build | PASS | 0.1 | gold v2 rebuilt from the review sheets, byte for byte |
| prompt build | PASS | 0.1 | prompt v3 rebuilt from the guideline, byte for byte |
| dates lookup | PASS | 0.0 | high-risk lookup lists 21 dated duties, Article 9 among them |
| relabel sample | PASS | 0.1 | the same 20 cases and descriptions are picked again |
| relabel score | PASS | 0.2 | kappa 0.92 again; every disagreement settled |
| practice prepare | PASS | 0.1 | practice data rebuilt from the benchmark, byte for byte |
| practice training starts | PASS | 9.1 | the owner's training command ran two steps and saved an adapter (not a training run) |
| bakeoff smoke | PASS | 4.3 | loaded and answered one case; Answer seconds: 1.52 (one answer, up to 400 tokens); Peak memory: 0.67 GB (limit 6.5 GB); Answer readable as a record: no |
| bakeoff run | PASS | 440.5 | 100 cases, 4.38 s per case, peak 1.71 GB |
| same answers | PASS | 0.1 | 100 of 100 raw answers match word for word; 100 of 100 identical labels |
| evaluate | PASS | 0.1 | tier correct 0 of 100; every measure identical to the committed evaluation |
| compare | PASS | 0.2 | comparison table rebuilt from the saved answers, byte for byte |
| copy unchanged | PASS | 0.0 | no committed file changed during the steps that ran |
| wiring audit | PASS | 0.0 | 14 rows, each exercised by a step that passed; every module wired |
| learning entries | PASS | 0.0 | 21 chunks, each with a complete entry |
