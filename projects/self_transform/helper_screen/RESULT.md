# Allowed to think, Inkling no longer needs either helper here

**With up to 400 thinking tokens, Inkling 2 Mini answered 474 to 477 of 480 judged requests, up from 230 with its answer forced. Qwen3.8 27B with thinking answered 478 and Qwen3.6 35B A3B answered 426.** Both helpers had passed the frozen rule against forced-answer Inkling. That lead came from forcing the answer. Thinking Inkling misses at most six of these requests, so no helper or transformation can add a meaningful number of answers on them.

Inkling's three thinking arms were [added after the freeze](ADDED.md) and before any output was graded. Self-Transform stays at Rung 2.

[Plan](PLAN.md) · [Added arms and statistic](ADDED.md) · [Locked sets](FREEZE.sha256) · Locked outputs [1](OUTPUTS-1.sha256), [2](OUTPUTS-2.sha256) and [3](OUTPUTS-3.sha256) · Grades and costs after group [1](evidence/report-1.json), [2](evidence/report-2.json) and [3](evidence/report-3.json)

## Answers

Each set has 240 requests in 20 jobs. Guessing would get about 42 per set. The base arm is Inkling after three passes with the prefix `Answer:` forced. Errors are the net lead in standard errors, by item as the plan defines and by job as [added](ADDED.md#added-statistic).

| Arm | Set A right | Net | Item errors | Job errors | Set B right | Net | Item errors | Job errors | Passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Inkling, three passes (base) | 126 | | | | 104 | | | | |
| Inkling, two passes | 85 | -41 | -4.35 | -3.83 | 60 | -44 | -4.45 | -4.54 | no |
| Inkling, one pass | 50 | -76 | -6.94 | -6.23 | 41 | -63 | -5.88 | -5.29 | no |
| Qwen3.6 35B A3B, direct | 109 | -17 | -2.25 | -2.48 | 112 | +8 | +0.91 | +0.85 | no |
| Qwen3.8 27B, direct | 147 | +21 | +2.57 | +2.10 | 140 | +36 | +3.93 | +3.36 | no |
| Qwen3.6 35B A3B, thinking | 208 | +82 | +7.82 | +6.36 | 218 | +114 | +10.16 | +9.74 | **yes** |
| Qwen3.8 27B, thinking | 238 | +112 | +10.58 | +8.72 | 240 | +136 | +11.66 | +12.57 | **yes** |
| Inkling, thinking at 0.9 (added) | 236 | +110 | +10.30 | +8.30 | 238 | +134 | +11.58 | +12.22 | yes |
| Inkling, thinking at 0.2 (added) | 238 | +112 | +10.49 | +8.56 | 236 | +132 | +11.40 | +11.91 | yes |
| Inkling, thinking at 0 (added) | 238 | +112 | +10.58 | +8.72 | 239 | +135 | +11.62 | +12.45 | yes |

- **Permission to think made the difference. The effort level did not.** Levels 0, 0.2 and 0.9 got 477, 474 and 474. Inkling opened a thought on every request at all three levels. Mean thought lengths were 179, 147 and 212 tokens.

- **Qwen3.8 27B with thinking missed two requests of 480.** It repaired 248 of the base arm's misses and lost none. It led in 39 of the 40 jobs and tied one. Leaving out any one job keeps its lead between 102 and 112 on set A and between 125 and 133 on set B.
- **Qwen3.6 35B A3B with thinking repaired 216 and lost 20.** It led in 38 jobs, tied one and trailed one. Only 7 of its 480 thoughts closed within 400 tokens. The other 473 were cut and the answer forced, and it was still right on 419 of those.
- **Qwen3.8 27B closed 467 of its thoughts**, at a mean of 205 tokens over all 480. One of its two misses followed a cut thought.
- **The item and job figures agree for both thinking arms**: far above three on set A and ahead on set B.
- **Answering directly, Qwen3.8 27B led on both sets.** It repaired 44 and lost 23 on set A, then repaired 60 and lost 24 on set B. Leaving out any one job keeps its lead between 16 and 24 on set A and between 31 and 40 on set B. It led in 25 of the 40 jobs and trailed in 9.
- **Direct, it still fails the rule as written.** The item and job figures agree: under three on set A, over three on set B. Pooling the sets gives +57, or 4.64 item errors and 3.89 job errors. The plan did not register pooling, so that figure decides nothing.
- **Direct, Qwen3.6 35B A3B changed sign again.** It was 17 behind on set A and 8 ahead on set B. It led one earlier panel and trailed the next.
- **Inkling needs its third pass here.** Stopping after two passes lost 85 answers across both sets. Stopping after one lost 139.

Inkling's most likely next token was one of the allowed options on 423 of the 480 requests.

## Checks made after grading

These four checks were made after the first group. They use the keys, so they are exploratory and decide nothing. [Script](after.py) · [output](evidence/after-1.json)

- **The second pass holds little that the third pass loses.** The third pass repaired 136 second-pass misses and destroyed 51 correct second-pass answers. Where the third pass was wrong and the second chose a different option, the second was right 24 of 82 times on set A and 27 of 106 on set B. Picking a random other option would be right about 17.6 and 22.2 times.
- **The third pass changed the choice on 324 of the 480 requests.** On 137 of those it moved from one wrong option to another. Agreement between the first two passes did not predict a stable answer: the third changed 145 of the 201 requests where they agreed and 179 of the 279 where they differed.
- **Confidence did not find those answers.** Four ways of choosing between the two passes by their scores got 115 to 119 on set A and 94 to 100 on set B. Always taking the third pass got 126 and 104. Choosing with the key would get 150 and 131.
- **Inkling's margin did not beat asking Qwen3.8 every time.** The best margin limit on set A asked on 186 requests and got 151, against 147 for always asking. The same limit on set B asked on 216 and got 137, against 140.

## Costs of this run

| Arm | CPU threads | Seconds for 480 | Peak memory, GB |
| --- | ---: | ---: | ---: |
| Inkling, three passes | 6 | 5,508.13 | 21.01 |
| Inkling, both early reads, extra | 6 | 3,221.59 | same process |
| Qwen3.6 35B A3B, direct | 6 | 710.96 | 20.26 |
| Qwen3.8 27B, direct | 8 | 2,319.18 | 16.34 |
| Qwen3.6 35B A3B, thinking | 6 | 18,319.72 | 20.44 |
| Qwen3.8 27B, thinking | 16 | 23,423.32 | 16.77 |
| Inkling, thinking at 0.9 | 6 | 22,690.80 | 25.43 |
| Inkling, thinking at 0.2 | 6 | 10,373.93 | 25.44 |
| Inkling, thinking at 0 | 6 | 13,144.35 | 25.42 |

The helpers' thinking arms generated 191,332 and 98,227 thinking tokens. That is 38 and 49 seconds a request, against 1.5 and 4.8 answering directly and 11.5 for the base arm.

All arms shared one machine at the same time and used different thread counts. These are the costs of this run. They do not rank speeds.

## What the sets are

Two authors each wrote 20 jobs of 12 items under the [writing contract](CONTRACT.md). A separate judge answered each set under the [judging contract](JUDGE.md) without the author's answers. The judges matched the authors on all 480 items, so [nothing was removed](evidence/roles.json).

All four sessions used one model family. Their agreement shows the items are unambiguous to that family. It does not show the items are fair to other models.

This is a development evaluation. The builder wrote the [practice items](evidence/practice/README.md) and set the difficulty on them, and saw neither set before it was locked.

## Departures from the plan

- [`assemble.py`](assemble.py) and [`report.py`](report.py) were written after the plan was frozen. `assemble.py` applies the plan's removal rule and was finished before either set arrived. It removed nothing.
- Three Inkling thinking arms and the job-level error were [added](ADDED.md) after the freeze and before any output was graded.
- The helpers' thinking arms ran beside the base arm, which slowed all of them.

## Replay

```bash
cd projects/self_transform/helper_screen
(cd evidence && shasum -a 256 -c ../FREEZE.sha256 ../OUTPUTS-1.sha256 ../OUTPUTS-2.sha256)
python3 -B -m unittest test_score
python3 -B report.py evidence q36 q38              # report-1.json
python3 -B report.py evidence q36 q38 q36t q38t    # report-2.json
python3 -B report.py evidence q36 q38 q36t q38t inkling-t9 inkling-t0 inkling-t2    # report-3.json
```
