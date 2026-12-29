# Exam overlap check, batches 01 and 02

**First result: do not train on batches 01 and 02 as they were.** 74 of the 200 examples describe
essentially the same scenario as an exam case, often in close paraphrase. Training on them
would teach the model those exam answers, so an exam score afterwards would not measure unseen cases.

## How it was found

The word-overlap check (`python -m lab.examples check`) passed every example: no pair with an
exam case scored above 0.12, against a cut-off of 0.5. That check compares wording, not meaning.
The paper session noticed that TD-0084 retells exam case GC-038. A separate Claude agent, one
that wrote no examples, then read all 200 examples and all 101 exam ids (the 100 cases in use
plus the swapped-in GC-101). It compared them by meaning and judged each candidate pair by
reading it. The build session confirmed four of the pairs by reading them itself
(TD-0005/GC-001, TD-0044/GC-010, TD-0030/GC-004, TD-0145/GC-090).

The examples' writer did not read the exam. The likeliest cause is that the exam and the
examples were both written by Claude from the same rulebook, so Claude reached for the same
scenarios. This is an inference, not a measured cause.

## Numbers, as found

- **Flagged pairs:** 75. They involve 74 training examples and 67 exam cases.
- **Rating:** about two thirds are close paraphrases. The rest share the same deciding facts in a
  different setting.
- **Labels:** the same in 73 of the 75 pairs. The two that differ differ only on the
  Article 50 flag (TD-0033/GC-005, TD-0137/GC-068).
- **Borderline, not flagged:** 43 more pairs, listed below.

One agent's judgement, not checked by a person.

## Flagged pairs (training id, exam id, CP = close paraphrase, SD = same deciding facts)

| Group | Pairs |
|---|---|
| Prohibited | TD-0005/GC-001 CP; TD-0006/GC-002 CP; TD-0105/GC-002 CP; TD-0003/GC-042 CP; TD-0004/GC-021 CP; TD-0104/GC-081 CP; TD-0007/GC-022 CP; TD-0008/GC-061 CP; TD-0109/GC-062 SD; TD-0101/GC-082 CP |
| High-risk, Annex III | TD-0127/GC-003 CP; TD-0029/GC-023 SD; TD-0030/GC-004 CP; TD-0129/GC-043 CP; TD-0033/GC-005 SD (flag differs); TD-0131/GC-064 CP; TD-0032/GC-045 CP; TD-0024/GC-026 CP; TD-0123/GC-087 CP; TD-0027/GC-006 SD; TD-0124/GC-065 SD; TD-0011/GC-025 SD; TD-0016/GC-084 CP; TD-0112/GC-078 CP; TD-0017/GC-007 SD; TD-0116/GC-085 SD; TD-0117/GC-086 SD; TD-0034/GC-008 CP; TD-0134/GC-066 CP; TD-0036/GC-027 CP; TD-0037/GC-047 CP; TD-0136/GC-067 SD; TD-0038/GC-028 CP; TD-0137/GC-068 CP (flag differs); TD-0138/GC-048 CP |
| High-risk, Annex I | TD-0039/GC-009 CP; TD-0040/GC-049 CP; TD-0041/GC-029 CP; TD-0042/GC-069 CP; TD-0140/GC-089 CP |
| Transparency-only | TD-0044/GC-010 CP; TD-0158/GC-012 CP; TD-0144/GC-032 SD; TD-0145/GC-090 CP; TD-0200/GC-053 CP; TD-0046/GC-033 CP; TD-0045/GC-072 SD; TD-0147/GC-052 SD; TD-0150/GC-031 CP |
| Minimal | TD-0064/GC-035 CP; TD-0067/GC-074 CP; TD-0072/GC-077 CP; TD-0072/GC-016 SD; TD-0163/GC-016 SD; TD-0073/GC-055 CP; TD-0161/GC-014 CP; TD-0162/GC-075 CP; TD-0165/GC-054 CP; TD-0167/GC-034 CP |
| Needs human review | TD-0084/GC-038 CP; TD-0080/GC-038 CP; TD-0179/GC-038 SD; TD-0081/GC-101 CP; TD-0083/GC-101 SD; TD-0180/GC-101 SD; TD-0181/GC-098 SD; TD-0183/GC-098 SD; TD-0085/GC-018 SD; TD-0087/GC-079 CP; TD-0184/GC-079 SD; TD-0090/GC-039 CP; TD-0093/GC-059 SD; TD-0192/GC-099 SD |
| Out of scope | TD-0095/GC-040 CP; TD-0099/GC-060 CP |

## Borderline, not flagged

TD-0001/GC-041, TD-0110/GC-041, TD-0103/GC-042 (closest to flagged), TD-0107/GC-001, TD-0108/GC-061,
TD-0002/GC-062, TD-0009/GC-062, TD-0102/GC-062, TD-0028/GC-003, TD-0128/GC-023, TD-0025/GC-006,
TD-0125/GC-006, TD-0111/GC-083, TD-0114/GC-083, TD-0018/GC-085, TD-0118/GC-085, TD-0119/GC-007,
TD-0020/GC-086, TD-0021/GC-088 (close), TD-0022/GC-088, TD-0135/GC-027, TD-0051/GC-051, TD-0061/GC-010,
TD-0159/GC-071, TD-0156/GC-052, TD-0151/GC-053, TD-0155/GC-030, TD-0052/GC-050, TD-0070/GC-097,
TD-0166/GC-015, TD-0164/GC-074, TD-0078/GC-057, TD-0174/GC-037, TD-0082/GC-101, TD-0182/GC-101,
TD-0188/GC-018, TD-0196/GC-020, TD-0096/GC-020, TD-0098/GC-100, TD-0199/GC-100, TD-0190/GC-019,
TD-0091/GC-019, TD-0198/GC-060.

## What this means

- **Nothing has been trained,** so no score is affected.
- **The owner decides the fix.** Options: replace the flagged examples with clearly different ones
  and run this check by meaning on every new batch; or keep them and report the exam only on the
  33 cases with no flagged neighbour.
- **The sealed final test needs the same check.** It too would be written with Claude's help, so a
  check by meaning against the training set has to run before it is used.
- **The lesson:** a word-overlap filter is not enough when one model writes both the exam and the
  training data. Check by meaning.

## After the fix

**The owner chose to replace the flagged examples,** then set the bar to *close retellings only*.

After the 74 were rewritten, a second agent compared all 200 examples with all 100 exam cases by
meaning, on a stricter reading than the first check. It found 18 close retellings and 51 pairs that
share the same deciding facts in a different setting. The exam covers nearly every rule in the
guideline, so the examples cannot avoid sharing rules with it: that is what they are for. A close
retelling is different, because it shows the model the exam case itself.

The 18 were rewritten and re-checked, then 3, then 1, until none was left (rounds in
`batches-01-02.record.md`). Each check was done by a fresh agent, and no person has checked them.

**What this means for the score.** Nothing has been trained yet. When it is, the exam will be
reported twice: on all 100 cases, and on only the cases that share no deciding facts with any
training example. If both rise, the rise is more believable than either alone.
