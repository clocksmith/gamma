# Retrieving four examples kept memory down at a cost

**On 160 later requests across 20 jobs, Inkling got both decisions right 120 times with four retrieved examples, 128 with each job's full history and 101 with no examples.** Retrieval retained 542 MB of host snapshots. Keeping all 20 histories separately retained 6.42 GB. The system that tried to pick a different method for each job [scored 125](consult/RESULT.md). All results use familiar development data.

[Queue](receipts/queues/retrieve.json) · [Compact receipt](receipts/queues/retrieve.zip) · [Per-job results](RETRIEVE-TABLES.md) · [Direct comparisons](receipts/queues/retrieve-overlap.json) · [Scoring contract](PLAN.md)

## Same jobs and same questions

The worker served 320 feedback requests in chronological order, then 160 new requests with no further feedback, followed by 20 exact repeat checks. Each turn changed job. The [input builder](inputs.py) chose up to four similar prior items from that job. The model read their corrected answers before answering the current pair. Each new request began from the common role and the same 3,000-token conversation. No advice was committed to that conversation. One job's examples never entered another's answers.

| Retrieval compared with | Fixed whole requests | Broke whole requests | Jobs better | Tied | Worse |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plain Inkling | 35 | 16 | 12 | 6 | 2 |
| Written rules | 33 | 23 | 9 | 7 | 4 |
| All corrected examples | 9 | 17 | 4 | 8 | 8 |

The model answered the first question correctly on 133 of 160 and the second on 144. Of the first 320 pairs, 81 needed a correction and 239 were confirmations. Retrieval helped relative to [plain Inkling](PLAIN.md) but lost more than it fixed relative to [saving all examples](CACHE.md).

## What the resident actually did

One AMD machine ran the same pinned private WebGPU worker and one Reploid scheduler for each method. The shared 7,835,222,016-byte expert bank was unchanged on exit. The repeated decisions, observations, routes and full score hashes matched. Recovery of the original history and both fact probes took 2.873 seconds. Existing services remained active. Four of the 480 original requests overlapped a change in the provider's observed GPU counters. Keep them in the totals.

| Recorded workload | Plain | Saved examples | Retrieval |
| --- | ---: | ---: | ---: |
| First 320 requests including feedback | 878.30 s | 1,075.44 s | 2,379.35 s |
| Median time per job for those 16 requests | 43.44 s | 53.91 s | 119.88 s |
| Later 160 requests | 445.25 s | 360.38 s | 1,332.91 s |
| Median later request | 2.753 s | 2.200 s | 8.347 s |
| Total including startup, checks and recovery | 1,535.48 s | 1,639.94 s | 4,036.89 s |
| Tokens read for the later 160 | 10,661 | 6,085 | 36,254 |
| Snapshot bytes after the first 320 | 541,851,648 | 6,416,138,240 | 541,851,648 |
| Peak tracked device bytes | 13,512,684,896 | 13,512,684,896 | 13,512,684,896 |

Retrieval reprocessed examples on every request. Preparing the [text index](lexical.py) occurred separately. The snapshot row excludes the example library, model, staged weights, driver allocations and verification files. All methods recorded 55,296,000 bytes of observations for numerical replay. The runs happened at different times, and only the plain worker included live correction readers. These totals cannot isolate a kernel speed difference. The 60-second learning allowance is for **extra** adaptation work per job. The table also shows the much larger cost of collecting answers.

## What survived replay

The strongest secondary readers reached 123/160. These ran on the host using the recorded observations. The trained output-row teacher scored 119. A 2,612-byte ordinary adapter reproduced every teacher decision. The reversible version at the same size agreed on 159 and scored 118. The host reconstructed all 960 original score pairs with maximum absolute score error below 0.000027. The test restored the addressed words and checked 360 cancellations across the replay variants. It did not time live adaptation on the GPU.

Run `python3 -B recount.py retrieve` from this directory to verify the receipt, tables and comparisons. With the original local [terminal rows](portable/extract.mjs), append `--rows "$ROWS"`. Full numerical re-execution also needs the private observations and trained files. No blind data were used. Independent confirmation is outstanding.
