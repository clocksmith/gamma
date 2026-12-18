# Skipping Coda reads saved time. The routing policy missed its target.

**Inkling skipped 134 extra reads and cut local batch time by 5.5% without changing any of 480 answers. The policy it accelerated scored 369/480 with 120 consultations. A local wording rule scored 370 with none.**

The [registered speed test](PLAN.md#exact-computation) passed. The [quality test](PLAN.md#transfer-to-new-jobs) failed before adoption could rescue it. Of the requests sent to Qwen, only seven could repair a local mistake. Even accepting just those seven would give 375, below the required 378.

[Inspect each decision](view/README.md) · [Scores and changes](evidence/report.json) · [Cost ledger](evidence/costs.json) · [Regime audit](AUDIT.md) · [Replay on another host](PORTABILITY.md)

## What transferred to new jobs

An independent author wrote 20 policies with 12 items each. A separate judge agreed on all 240 labels. Each item was asked two ways, once about eligibility and once about ineligibility. Each request had its own complete Yes or No answer. The two phrasings are paired observations of the same item. We counted how often **both** answers were correct. Models saw only the question being answered.

No strategy received new training. We carried over [the original fits](../readouts/TEACHING.md). For each of 24 batches, selective methods could buy five answers for 20 requests. The local rewrite always asks about eligibility and reverses the answer for an ineligibility question. This is valid for these exact complements. The rewrite controls use the measured positive responses twice, charging two full prompts, with no cache discount.

| Strategy | Eligible /240 | Ineligible /240 | Total /480 | Both right /240 | Qwen calls | Serving components, s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Plain Inkling | 185 | 183 | 368 | 172 | 0 | 1,546.66 |
| Calibrated local | 183 | 184 | 367 | 172 | 0 | 1,546.66 |
| **Local rewrite** | **185** | **185** | **370** | **185** | **0** | **1,524.10** |
| A · Low confidence | 182 | 178 | 360 | 165 | 120 | 1,616.17 |
| N · Local No first, then low confidence | 186 | 184 | 370 | 164 | 120 | 1,615.08 |
| Rewrite with A | 182 | 182 | 364 | 182 | 120 | 1,593.89 |
| F0 · Learned from final output | 186 | 177 | 363 | 164 | 120 | 1,614.51 |
| FC · Learned with tuned readouts | 184 | 182 | 366 | 167 | 120 | 1,614.95 |
| FD · Learned with Coda, shortcut | 186 | 183 | 369 | 169 | 120 | 2,513.65 |
| Qwen alone | 179 | 169 | 348 | 158 | 480 | 274.71 |

The first [readout comparison](../readouts/RESULT.md) gave FD 172/240 against A's 167. On these new jobs FD again beat A on each wording, gaining nine overall. But the rule required eight more correct than **every** registered rival, with each lead surviving removal of any one job. Its lead over plain Inkling was one and ranged from -2 to +5 after omitting a job. It trailed each of the two leading controls by one. The rewrite and N tied on requests, yet the rewrite solved both phrasings for 21 more items. The rewrite repaired 13 local errors and spoiled 11 correct answers. It gave consistent answers on every pair, including 55 pairs where both answers were wrong.

## Finding a useful call and acting on it

Each row below uses exactly the same 120 replies before and after deciding whether to accept. Offered repairs and risks count what would change if every reply were used. The last two columns count the actual changes relative to plain Inkling. Agreements cost a call too.

| Selection | Local errors found /112 | Repairs offered | Correct answers at risk | Always accept /480 | Repairs made | Answers spoiled |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 53 | 20 | 28 | 360 | 20 | 28 |
| N | 44 | 19 | 17 | 370 | 19 | 17 |
| F0 | 10 | 4 | 11 | 361 | 3 | 8 |
| FC | 18 | 5 | 8 | 365 | 4 | 6 |
| FD | 17 | 7 | 9 | 366 | 7 | 6 |

**All 60 FD calls on ineligibility questions returned the same vote as Inkling.** Three were shared mistakes. The 60 replies took 34.06 seconds. Qwen could have repaired 19 other local mistakes on that wording. FD missed every one. On eligibility questions it found seven of 18 repairs. Across both phrasings FD accepted 104 agreements, made 13 switches and correctly declined three harmful switches. The declined calls cost 1.72 seconds. This raised the score from 366 to 369.

Across the full [panel of alternatives](evidence/value.json), Qwen alone could repair 37 mistakes but would spoil 57 correct answers. Both models missed 75 requests. The five-call cap leaves room for 36 repairs in hindsight. The resulting 404/480 ceiling requires knowing which answers are right in advance.

### Forecast versus outcome

The [supplemental forecast check](value.py) was committed at `e972f1593` before collecting replies. It asks what happens if a reply is used unconditionally. Each method predicts a signed change of +1, 0 or -1 in expectation. An estimate of zero on every request has mean squared error 0.19583. The final-output estimate was slightly better on the full set. All three were worse than zero on their respective selected lists.

| Forecast | Predicted net on 120 calls | Actual net before adoption | Actual net on 360 skipped | Mean squared error on all 480 |
| --- | ---: | ---: | ---: | ---: |
| F0 | +7.44 | -7 | -13 | 0.19545 |
| FC | +17.07 | -3 | -17 | 0.21309 |
| FD | +16.63 | -2 | -18 | 0.21202 |

## The exact shortcut

In the full method Inkling runs its six final layers, the Coda, on earlier states from passes one and two for every prompt. The shortcut first reads pass two. For each request it bounds how high the consultation priority could be for **any** first-pass answer. It opens the most promising states until even the highest remaining bound falls below the fifth-best known priority. It still runs the complete ordinary local model on every request.

Both paths ran all 480 prompts separately on one resident Inkling. Each path processed 35,912 input tokens. Full-first and shortcut-first batches alternated, with both wordings equally represented in each order.

| Measured work | Full | Shortcut |
| --- | ---: | ---: |
| Extra Coda applications | 960 | 826 |
| Coda and ranking, s | 1,041.28 | 897.16 |
| Total across 24 local batches, s | 2,588.01 | 2,445.74 |
| Median local batch, s | 107.94 | 102.86 |
| Largest retained first-pass states, MB | 3.06 | 55.96 |
| With the same 120 helper calls, s | 2,655.92 | 2,513.65 |

The shortcut saved **13.84% of Coda and ranking time** and **142.27 seconds overall** on the local batches. It was faster on all 24 batches. Savings were 70.55 seconds when the full method ran first and 71.72 seconds in the reverse order. Holding up to 20 first-pass states cost 52.90 MB more at the peak. These are batch measurements. They give no single-request latency guarantee.

All paired prompt hashes, token counts, local gaps, tuned projections, second reads, opened first reads and corresponding priorities matched exactly. Both lists of 120 selections, all adoption decisions and final votes matched. An [independent numerical check](BOUNDS.md) used just the shortcut records. Even the [closest skipped request](evidence/bounds.json), `p09-11+`, fell at least 0.00099 below its cutoff at the highest possible first-pass score.

## Accounting and reproduction

The [Inkling worker](evidence/local/ledger.json) took 5,102.59 seconds for both paths, including compilation, verification, loading and parity checks. Its process peaked at 21.00 GB. The [helper worker](evidence/peer/ledger.json) took 302.11 seconds, including verification and startup. Its server peaked at 20.22 GB. We collected every reply once for evaluation, totaling 34,038 tokens and 138,144 prompt bytes. FD would use 8,363 tokens and 34,397 bytes. Calls were local over a private socket. No paid credits, network inference, GPU or blind reserves were used.

The service table sums attributed measurements. It excludes startup, teaching and offline scoring. Qwen used a different optimized runtime and quantization. The [physical workers](evidence/costs.json) together took 5,404.70 seconds. The scoring host spent another 98.93 ms on selection, 124.12 ms on adoption, 120.82 ms on costs and 136.00 ms on grading. The shared [earlier teaching run](../readouts/TEACHING.md#cost-before-evaluation) took 1,863.43 seconds including 240 helper calls, plus 69.26 ms for fitting policies. This study reused those fits. [Case writing and judging](REPLAY.md#inputs-and-authority) took 150 and 33 seconds respectively.

The [protocol](PLAN.md) was frozen at `0e11dd165`. We locked [selections](evidence/choices.json) at `63f014b88` before asking Qwen and [adoptions](evidence/decisions.jsonl) at `4dab4cc87` before opening the keys. The [separate scorer](independent.py) reproduced every score. The first attempt to recompute scores on a Mac encountered platform-dependent rounding before writing any choices. The original [strict replay](REPLAY.md) ran on the recording host. For a different platform use the [additional check](PORTABILITY.md).

These are controlled development tasks with separate author and judge roles on a shared filesystem. No deployment, learning advantage or promotion follows. The simpler local rewrite is the comparison to keep on this particular paired task. A general assistant would need to verify that changing the wording preserves the request.
