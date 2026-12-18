# More experience led to two worse lesson choices

**The learned rule scored 86/120 on 20 transfer jobs. Keeping the latest confirmation scored 88.** The rule departed from that choice on two jobs. It lost one answer on each and repaired none. Showing all six examples scored 92, the highest count, and took more than twice the inference time of showing one.

The [registered screen](PLAN.md#decision-and-costs) failed. Inkling benefited from examples on these jobs. Learning which example to keep did not beat the simpler choices. The result stays at Rung 2.

[Recorded comparison](evidence/evaluation/report.json) · [Changed requests](evidence/changes.json) · [Costs](evidence/evaluation/costs.json) · [Replay](REPLAY.md)

## The choice that failed

Each job supplied six verified examples followed by six more decisions. A correction records an item the plain model missed. A confirmation records one it solved. The candidate lessons were the latest of each kind. If only one kind was present, all one-lesson strategies used the most recent item. The [teaching run](TEACHING.md) measured both prompts on the same later requests. We fitted one rule on eight jobs (A), another on the next 12 (B), and the primary rule on both groups (AB).

The [transfer choices](evidence/evaluation/policy.json) were fixed at `0a087b381` before running a demonstration prompt on any transfer job. Sixteen jobs had both kinds. A always chose the confirmation, B chose ten corrections, and AB chose two. Both AB changes picked the most recent lesson. Changing from `j25-03` to `j25-10` spoiled `j25-01`. Changing from `j35-10` to `j35-01` spoiled `j35-02`. All other answers matched A. No future labels, questions or helper choices entered the selection.

### Complete answers and what changed

Repairs and losses below are relative to plain Inkling. The last column counts the 96 requests from jobs with both lesson types. Each decision compares the probabilities of the next Yes and No tokens. The specialist methods make no helper calls.

| Method | Correct /120 | Repairs | Losses | Both types /96 |
| --- | ---: | ---: | ---: | ---: |
| Plain Inkling | 82 | 0 | 0 | 61 |
| Calibrated Inkling | 81 | 0 | 1 | 60 |
| Latest lesson, the reset control | 85 | 15 | 12 | 64 |
| Latest correction | 86 | 14 | 10 | 65 |
| Latest confirmation | 88 | 20 | 14 | 67 |
| A frozen | 88 | 20 | 14 | 67 |
| B alone | 84 | 17 | 15 | 63 |
| **AB learned on both groups** | **86** | **20** | **16** | **65** |
| Keep six, show nearest | 89 | 21 | 14 | 66 |
| Keep and show all six | **92** | 19 | 9 | 71 |
| Qwen alone, without examples | 90 | 18 | 10 | 70 |

AB needed three additional correct answers over each of plain, last, correction and confirmation, plus a positive lead after removing any one job. The leads were +4, +1, 0 and -2. Against corrections it fixed 14 and spoiled 14. Against the reset control it fixed eight and spoiled seven. Its lead over that control ranged from -1 to +3 with one job removed. AB fell two behind A even though it saw feedback from 12 more jobs. This tests transfer of one fixed fitting procedure. It gives no causal evidence of recursive improvement.

There was room to select better. The correction won five jobs and the confirmation nine. Two other jobs tied with distinct lessons and four had just one kind. Picking the better of the two for each job in hindsight would get 97. An equal random choice would average 87. The better choice could change from job to job even though both types used a single slot.

### What keeping six bought

Showing all six examples solved three more than retrieving one. On the same requests it repaired 13 of retrieval's errors but spoiled ten of its correct answers. Relative to plain Inkling, the longer prompt actually made two fewer repairs than retrieval. It prevailed by preventing five additional losses in aggregate.

The full prompt repaired 19 Qwen misses but lost 17 answers Qwen got right. Its two-answer lead could disappear when omitting one job. Qwen answered the original prompts without feedback in a different runtime. This is a reference for the available alternative, with no claim of general superiority.

## Price of learning and serving

[Measured prompt times](evidence/evaluation/costs.json) include rendering, encoding and model computation. All example paths received the same six feedback opportunities per job, even those keeping only one item. The original 120 local feedback decisions cost 386.22 seconds and 8,981 tokens. That acquisition cost is additional to the table. The plain and Qwen rivals can answer directly.

| Serving path | Stored lesson bytes | Input tokens | Prompt time, s |
| --- | ---: | ---: | ---: |
| Plain local | 0 | 8,933 | 386.75 |
| Latest example | 2,092 | 11,963 | 512.95 |
| Latest correction | 2,137 | 12,071 | 517.13 |
| Latest confirmation or A | 2,117 | 11,975 | 513.18 |
| B | 2,106 | 12,017 | 514.89 |
| AB | 2,103 | 11,981 | 513.19 |
| Nearest | 12,511 | 11,985 | 512.63 |
| All six | 12,511 | 27,179 | 1,158.61 |
| Qwen only | 0 | 8,412 | 67.66 |

Using all six consumed 645.98 additional seconds over retrieval. Lookup and matching took 4.46 ms in total for retrieval. The AB lookup took 2.06 ms. The three fitted strategies together occupied 316 additional serialized bytes. The 120 Qwen observations used 35,138 prompt bytes from the previous offline run. All inference ran on the same host without a paid service.

The teaching and transfer workers ran for 956.25 and 2,507.08 seconds. These include separate builds, checkpoint verification, startup and control prompts. Each distinct model input ran once per request in this comparison. We assigned the full observed time to each strategy using it. Thus the individual paths overlap. The [transfer receipt](evidence/evaluation/out/receipt.json) records 418 distinct inputs, 57,091 tokens, 2,439.60 seconds serving them and a peak of 21.09 GB. The scoring host took another 68.29 ms to prepare the input, 62.01 ms to select, 239.61 ms to grade and 241.77 ms to check the files. [Teaching costs](TEACHING.md#what-it-cost) include fitting. [Case authorship](../readouts/PRACTICE.md) and [prior model observations](../readouts/RESULT.md#what-the-computation-cost) were shared across studies.

## Undo and scope

All 960 [transfer contexts](evidence/evaluation/files.json) reconstructed from stored files. Removing and restoring one file preserved the other 19 in all 160 trials. AB used at most 127 temporary bytes for this check. Across its 20 jobs, saving and verifying took 1.68 ms, removal 1.00 ms and restoration 1.59 ms. The complete AB audit took 18.39 ms, including those removals and restorations. The before and after plain control prompts recovered the earlier prompt hashes, token counts and score gaps exactly. File reconstruction alone says nothing about an active conversation.

The method and [independent grader](independent.py) were frozen before opening the readout evaluation key. These jobs are unfamiliar to the lesson learner but reused from that other study. The result is development evidence. The content and difficulty of corrections and confirmations differ. A fixed preference for all confirmations would have missed five jobs where corrections did better. The open question is how to predict which later requests a demonstration will repair and which correct ones it will disturb.

For offline reproduction use the [replay instructions](REPLAY.md), then run `python3 -B costs.py teaching`, `python3 -B costs.py evaluation` and `python3 -B differences.py` here. The last check recovers the changed request IDs for every pair of methods from the original decisions.
