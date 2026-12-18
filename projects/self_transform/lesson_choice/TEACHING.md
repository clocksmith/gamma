# Choosing one demonstration cleared the teaching check

**Even the better example in hindsight for each teaching job would score 92/120, one below answering without an example.** The [registered screen](PLAN.md#decision-and-costs) asks a narrower question. Choosing the better example could improve on the stronger constant by six answers, with four jobs favoring corrections and eight favoring confirmations. The screen permits a transfer test. The test must still beat the plain model.

| Method | First eight jobs /48 | Next 12 jobs /72 | Total /120 |
| --- | ---: | ---: | ---: |
| Plain Inkling | 34 | 59 | 93 |
| Calibrated | 35 | 56 | 91 |
| Qwen alone | 35 | 60 | 95 |
| Latest correction | 32 | 50 | 82 |
| Latest confirmation | 39 | 47 | 86 |
| Latest example of either kind | 36 | 45 | 81 |
| A, learned on first eight | 39 | 47 | 86 |
| B, learned on next 12 | 32 | 52 | 84 |
| AB, learned on all 20 | 38 | 48 | 86 |
| Better candidate per job in hindsight | 39 | 53 | 92 |

Of the 20 jobs, 15 had both kinds of feedback. On those 90 requests, confirmations won 62 to 58. A fair coin between candidates would average 60. The other five jobs had only one available kind and the strategies used the most recent lesson. Across all 20 jobs the coin would average 84.

Only A on the next 12 jobs tests this strategy outside the jobs it saw. The program [recorded its choices](evidence/teaching/b-choices.json) before fitting on B. It gained four answers and lost two against taking the latest example. Against plain Inkling it gained two and lost 14. AB's fit on all 20 repaired nine and spoiled 16 against plain Inkling. [Paired outcomes](evidence/teaching/report.json)

## What it cost

The [worker](evidence/teaching/out/ledger.json) used 956.25 seconds, including 52.46 seconds of checkpoint verification and four plain control prompts. It completed [210 distinct demonstration prompts](evidence/teaching/out/receipt.json) in 886.90 seconds, using 20,774 tokens and peaking at 20.96 GB. Each plain control before and after the trial matched the archived local result exactly.

The [cost breakdown](evidence/teaching/costs.json) also assigns 390.87 seconds to Inkling's 120 original feedback decisions. On the later requests plain Inkling cost 389.23 seconds and Qwen cost 67.69 seconds at 35,391 prompt bytes. The one-example AB path took 504.63 seconds for its 11,819 tokens, separate from feedback. All previous observations are reused from the [readout study](../readouts/TEACHING.md). They were collected once.

[Strategy fitting and choosing](evidence/teaching/fit.json) took 1.50 ms for A and 1.52 ms for the subsequent update. Including interpreter startup and file access, selection took 71.30 ms and grading 105.46 ms. The storage experiment took 194.41 ms. AB kept 2,088 bytes across 20 files, with at most 128 bytes for a temporary revision. All six strategies rebuilt 120 contexts each. All 120 removals and restorations across the strategies preserved the other files. This test concerns [stateless prompt reconstruction](evidence/teaching/files.json).

## Transfer lock

Keep the [strategy](evidence/evaluation/strategy.json), [selected lesson IDs](evidence/evaluation/policy.json) and [input manifest](evidence/evaluation/INPUTS.sha256) fixed. Among the 16 transfer jobs offering both kinds, A chose zero corrections, B chose ten and AB chose two. Each other job gets its latest lesson. The next comparison needs 418 distinct prompts for 120 later decisions. The teaching sources and evaluation methods were frozen before opening the earlier readout key. The transfer jobs were used for that different evaluation, so this is development evidence.
