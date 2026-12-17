# Keeping feedback helped more than any extra training tested here

**One resident Inkling went from 101 to 128 complete answers out of 160 by keeping each job's corrections and confirmations. A small private reader got 132. A larger model given the same examples got 116 and answered faster.** Keep the examples, offer the private reader as a separate suggestion and leave cross-job sharing off. This is development evidence about two decisions per item. Self-Transform stays at Rung 2.

[Recount of 84 entries](comparison.json) · [Independent arithmetic check](crosscheck.py) · [Headroom](headroom.json) · [Goal and evidence standard](../../INTENT.md)

## What changed on the same requests?

Twenty fictional jobs received 16 pieces of feedback each. Another eight requests per job got no feedback. Both decisions must be right to earn credit. The job is supplied. Each line compares a rival with Inkling given all corrections, on the same 160 later requests. A gain means Inkling got both decisions right and its rival missed at least one. Drop one job at a time to see how much the net difference depends on it. These ranges show sensitivity to omission, without giving a confidence interval for new jobs.

| Rival | Rival correct | Inkling gains | Inkling losses | Jobs better / tied / worse | Net lead after dropping any one job, /152 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Plain Inkling](../PLAIN.md) | 101 | 40 | 13 | 14 / 3 / 3 | 23 to 30 |
| [Four retrieved examples](../RETRIEVE.md) | 120 | 17 | 9 | 8 / 8 / 4 | 6 to 9 |
| [Written application rules](../RULES-RESULT.md) | 110 | 39 | 21 | 12 / 5 / 3 | 14 to 21 |
| [Qwen 35B plain](../giant/RESULT.md) | 103 | 40 | 15 | 12 / 4 / 4 | 21 to 27 |
| [Qwen 35B with examples](../giant/RESULT.md) | 116 | 23 | 11 | 10 / 4 / 6 | 9 to 13 |
| [Inkling with examples and its private reader](../CACHE.md) | 132 | 1 | 5 | 1 / 15 / 4 | −5 to −2 |

The private reader changed eight complete predictions. Five became right, one became wrong and two stayed wrong. That left two more complete successes across all 480 original turns because the reader also made two more mistakes during teaching. After [transfer to another GPU](../delivery/RESULT.md) it tied that peer's ordinary examples 130 to 130. The supplementary [cross-job reader](../pool/RESULT.md) reached 134 here, but removing one job could alter a surviving job. This conflicts with independent removal.

## How much room did each mechanism leave?

Take a deliberately impossible selector that knows each correct answer. How many complete requests could it solve by choosing one of the outputs already recorded? The [calculation](headroom.py) keeps this separate from any actual algorithm.

| Set of recorded alternatives | Complete answer present | All agree and all wrong |
| --- | ---: | ---: |
| Full examples and the private reader | 133 | 25 |
| Full examples plus six trained final projection adapters | 139 | 19 |
| 25 entries based on the same full history, including the compiled outputs and pooled corrections | 142 | 16 |
| Full history, four retrieved examples, plain Inkling | 146 | 9 |
| Those three plus selective storage | 148 | 7 |
| All seven histories, adding a separate job context, first examples and a guide written by Inkling | 155 | 3 |
| Full history plus handwritten rules | 149 | 7 |

Seven histories contained 13 more correct answers than 25 ways of reading or modifying one history. On ten requests only one of the seven histories gave the right pair. Running all seven has serious storage and latency costs. No system here reliably recognizes the right answer in advance. A different context is worth investigating only if the system can choose when to use it and pay for it.

## Serving cost

One AMD GPU ran one worker at a time. The first three rows staged half the expert weights on the host. The last two put the whole expert bank in GPU buffers and shared the unchanged history among jobs. Timing includes the work each actual worker did, including recording data for comparisons. The same worker produced both the example answer and the small reader answer in the final two rows. Keeping every example with the newer placement exactly reproduced the earlier predictions. Hardware trials were separate, with different instrumentation. Read [placement](../resident/RESULT.md) and [storage](../surprise/RESULT.md) before comparing times.

| History | Correct during teaching /320 | Later /160 | Across all /480 | Teaching s | Later median / p95 s | Whole worker s | Retained history GB | Peak GPU buffers GB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Plain | 223 | 101 | 324 | 878.30 | 2.753 / 3.290 | 1,535.48 | 0.542 | 13.51 |
| Retrieve four | 239 | 120 | 359 | 2,379.35 | 8.347 / 8.783 | 4,036.89 | 0.542 | 13.51 |
| All examples | 243 | 128 | 371 | 1,075.44 | 2.200 / 2.554 | 1,639.94 | 6.416 | 13.51 |
| All examples with shared chat | 243 | 128 | 371 | 638.16 | 1.231 / 1.389 | 1,009.36 | 2.983 | 21.24 |
| Mistakes and first examples | 240 | 129 | 369 | 531.63 | 1.213 / 1.364 | 893.74 | 1.528 | 21.24 |

* **Shared chat and all examples.** The 20 lesson files held 35,027 bytes. With both optional readers they held 332,627 bytes before packaging. A warm history restore took a median 55.73 ms. Reconstructing the deleted job took 20.28 s. Initial model setup took 49.39 s and reading the shared chat 61.80 s. Teaching includes answering the requests, updating the job and recording checks. Twenty repeats took 25.12 s. Restoring the original conversation and rechecking its two answers took 1.90 s. This worker used advisory branches. For committed conversation turns see [the separate chat trial](../chat/RESULT.md).
* **Other baselines.** The handwritten code took an external agent 1,145.67 s to prepare and a Mac CPU 4.59 ms to answer all 160 once loaded. Qwen's median with examples was 0.961 s and its full pair of 160-request arms took 261.63 s together. These competitors received earlier feedback in a batch. Neither reproduced the 320 earlier interactions and the same recovery protocol. Do not fill these missing costs with zero.
* **Model changes.** The [six internal controls without examples](../down/PLAIN.md) got 102–110. [With examples](../down/CACHE.md) they got 122–130. They used 13,968 to 221,328 additional bytes per job. The [compiled output variants](../portable/PLAN.md) reuse recorded states. The ledger records preparation and host replay separately from obtaining those states. Disk size, host history, process RSS and GPU buffers answer different questions. Some allocations overlap on unified memory.
* **Hindsight.** An [observed switch to code](../consult/FALLBACK.md) reached 141 after comparing ten thresholds on the same answers. It needs the full example path as well as the rule author. The threshold is exploratory. It must compete on fresh cases before an adoption decision.

## Recompute the ledger

The 84 rows give 61 distinct answer sequences. Several sizes and arithmetic implementations reproduce other rows. They share inputs and observations. The [recount](recount.py) records the measurement type, parent where applicable, costs, hashes of the 31 inputs and all later decisions in a common order. Costs with a shared parent require that parent too. For text-only methods, one clock covers the corresponding family. The file size of a reader is its serialized layout across 20 jobs. The 3,486 pairwise comparisons include every job and an exact descriptive sign-flip tally over the 20 differences. That tally assumes hypothetical exchangeable signs. It confers no confirmatory significance after exploratory choices.

Use the [open development data](../rebuild_open.py) only. From the version directory, use a destination that does not yet exist.

```sh
shasum -a 256 -c -s ledger/RESULT.sha256
python3 -B rebuild_open.py /new/open
python3 -B ledger/recount.py /new/open/truth.json /new/compare.json own short note pool selective plain-fits cache-fits text readers files
cmp ledger/comparison.json /new/compare.json
python3 -B ledger/crosscheck.py /new/compare.json /new/open/truth.json .
python3 -B ledger/headroom.py /new/open/truth.json /new/ceilings.json
cmp ledger/headroom.json /new/ceilings.json
```

Independent physical replay and fresh blinded work remain necessary. No real user work, automatic actions, deployed feature or change to a prior study is covered by this result.
