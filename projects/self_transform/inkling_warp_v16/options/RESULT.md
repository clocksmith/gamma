# A simple warning caught 28 of 32 errors and missed four

**Marking low-confidence replies sent 55 of the 160 later requests for review. Four mistakes slipped through on the other 105.** The rule learned from each job's earlier mistakes caught the same number of errors while requesting four more reviews. Keep the simpler warning for comparison. Neither rule improved the original 128/160 answers or established a safe threshold for automatic actions.

[Forecasts frozen without the later labels](predictions.json) · [Plan and limitations](PLAN.md) · [Independent arithmetic](score_flags.py) · [Scores](scores.json) · [Second opinion limits](bounds.json)

## What the assistant could have shown before the next correction

Each request had two yes or no decisions. At each step, normalize the two model scores and take the probability of the chosen answer. Multiply the two numbers along the actual answer path. This ranks confidence. A product of 0.90 does not establish a 90% chance that both answers are right.

The simple rule warns below 0.90. The local memory warns at or below the highest confidence of any previous wrong answer for this job, including a cold-start warning before its first label. The complete [predictor](warn.py) uses the existing outputs and earlier feedback, with no additional model calls. It saves 12 bytes per job before identifiers and packaging. Replaying each job alone gave identical warnings. The score check uses a separate 50-digit softmax calculation and recomputes each prior record from scratch.

| Original method on the later 160 | Both right | Simple warnings | Missed errors | Learned warnings | Missed errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plain Inkling | 101 | 118 | 7 | 108 | 7 |
| Four retrieved examples | 120 | 87 | 6 | 82 | 6 |
| Keep mistakes and first examples | 129 | 90 | 2 | 85 | 5 |
| Keep all feedback | 128 | 55 | 4 | 59 | 4 |

With full feedback, the two sets of four missed errors shared only two requests. Both accepted the wrong decision to book a room for a meeting with a possible third attendee and another meeting with someone joining by phone. A simple warning also missed a short audiobook and a game with spectators. The learned warning instead missed an inquiry about printed copies and a choir that recovered its pitch. The [handwritten code](../RULES-RESULT.md) got three of the four simple-rule misses right. That observation uses the known outcomes and cannot justify replacing future answers automatically.

During teaching, before the 320 corrections, full history missed 77 requests. The simple rule warned on 153 and missed 10 errors. The local memory warned on 114 and missed 36. Even the 160 most confident of those training-time predictions contained ten errors. Among the 80 most confident later responses, all 80 were right. Selecting that half used scores for the whole batch, including requests that had not arrived yet.

The owner would still have to read and judge 55 suggestions under the simple rule. Even if every warning were resolved perfectly, 156/160 is an upper bound on the combined work. These decisions were replayed after the original outcomes were known, with no measured human review time. See the [ledger](../ledger/RESULT.md) for original model costs. This study changes no model predictions or previous scores.

## Why another fixed second opinion cannot reach 90% here

The [calculation](bounds.py) grants a chooser knowledge of the correct answer. It can accept the original complete answer or a second complete answer. It cannot edit either. The target of 144 is 90% of 160. All observations are on the familiar development stream.

| Second Inkling history added to full feedback | Highest possible correct /160 |
| --- | ---: |
| Same examples outside the chat | 133 |
| Four retrieved examples | 137 |
| Mistakes and first examples | 138 |
| First instance of each answer pair | 139 |
| No examples | 141 |
| Guide written by Inkling | 143 |

Even perfect selection between full feedback and any **one fixed** second history misses 144. The best two extra histories together raise the ceiling to 148. Choosing freely across all seven reaches 155. The separate application code plus full feedback reaches 149. These ceilings say nothing about whether a system can identify the correct answer.

Even allowing all six extra histories on the 32 least confident requests would top out at 145 with a perfect chooser. On the same 32, a single guide tops out at 140 while retrieving four examples tops out at 137. The original recorded calls for those 32 alone totaled 76.5 and 268.4 seconds respectively, on the hardware layouts used in each source recording. These sums exclude shared setup, guide preparation and recovery. No such mixed service ran.

## Reproduce from the public examples

From the version directory, use a fresh destination.

```sh
shasum -a 256 -s -c options/FREEZE.sha256
shasum -a 256 -s -c options/RESULT.sha256
python3 -B rebuild_open.py /new/stream
python3 -B options/bounds.py /new/stream/truth.json /new/bounds.json
cmp options/bounds.json /new/bounds.json
python3 -B options/warn.py /new/forecasts.json
cmp options/predictions.json /new/forecasts.json
python3 -B options/score_flags.py /new/stream/truth.json /new/scores.json
cmp options/scores.json /new/scores.json
```
