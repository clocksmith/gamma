# Keeping the examples helped fourteen of twenty jobs

**On a physical AMD peer, Inkling answered both questions correctly on 128 of 160 later requests after keeping a separate history of examples for each job.** The [plain model](PLAIN.md) got 101. [Application code](RULES-RESULT.md) got 110. Keeping the examples cost 6.42 GB of host snapshots after learning. That cost matters on a small machine.

[All jobs and costs](CACHE-TABLES.md) | [Paired counts](receipts/queues/cache-overlap.json) | [Request queue](receipts/queues/cache.json) | [Evidence archive](receipts/queues/cache.zip) | [Plan](PLAN.md)

## How much did it learn?

The assistant took turns at 20 different jobs in the same 3,000-token conversation. It issued advice in temporary branches. It saved the actual feedback as the completion of each prior request for that job, replacing any mistaken recommendation. Each job supplied 16 examples. The first 320 responses needed 77 corrections and received 243 confirmations. No additional feedback arrived on the final 160.

| With examples compared with | Fixed | Spoiled | Jobs up | Tied | Down | Both wrong |
|---|---:|---:|---:|---:|---:|---:|
| Base Inkling | 40 | 13 | 14 | 3 | 3 | 19 |
| Base with the primary correction reader | 36 | 12 | 15 | 2 | 3 | 20 |
| Handwritten application code | 39 | 21 | 12 | 5 | 3 | 11 |

Both questions must match on each request. The first question went from 124 to 136 right and the second from 130 to 151. Podcast recording, window gardening and language study gained four complete requests each. Studio setup lost three. The [job list](jobs.json) contains the actual questions. The user supplies the job identity. The assistant did not discover it.

## What did it cost?

One private Reploid scheduler and one resident Inkling served the full stream. The ledger includes all 500 requests, counting 20 repeats. The 16 feedback turns took a median 53.91 seconds per job, with a maximum of 55.49. The worker used 288.08 seconds in total after answers to record feedback, including building the corrected cache entries.

| Wall time or storage | Plain run | Keeping examples |
|---|---:|---:|
| First 320 requests with updates | 878.30 s | 1,075.44 s |
| Later 160 requests | 445.25 s | 360.38 s |
| Median later request | 2.753 s | 2.200 s |
| Full run with setup, checks and recovery | 1,535.48 s | 1,639.94 s |
| Tokens actually read on the later 160 requests | 10,661 | 6,085 |
| Host snapshots after feedback | 541,851,648 B | 6,416,138,240 B |
| Peak host snapshots including handoff | 541,851,648 B | 7,003,406,336 B |
| Peak tracked device allocations | 13,512,684,896 B | 13,512,684,896 B |

A ready snapshot already includes the job title and questions. The plain run read them again and also computed five live corrections. The runs were serial with different shared work. Their time difference cannot establish a latency advantage. Memory counts refer to the implementation tested. Each saved history contains copies of shared content. A cache with shared pages could cost less. Peak sampled process RSS was 15,702,745,088 bytes. Avoid summing overlapping counters.

The original conversation and both prior probes passed the checks after learning and after the last request. One scored round repeated with matching decisions, recorded states and logit hashes. The 7,835,222,016-byte expert bank passed its digest check. The live provider was separate, with one change of its GPU activity counter during the 480 original requests. These were temporary consultations with two probes, a limited test of retention.

## What did a second correction buy?

Using the same observations, the [secondary readers](replicate.py) ran on CPU in chronological order. At each turn only the preceding feedback was available. The primary reader got 131, the small one 132 and terminal-only 131. The small reader corrected five complete answers and spoiled one. The small reader also got two fewer right than the cached model during the 320 earlier requests. Its 132 is the best observed count among several alternative sizes. A second process reproduced every prediction. We have no GPU serving time with these secondary corrections enabled on the cached path.

We [pinned the programs](portable/feedback/cache.json) from the first 320 state pairs before transferring the complete stream. A new process regenerated every one of the 180 programs and 20 real-valued directions identically. The dense teacher got 130. Matching its responses at four bits gave 129 on the original checkpoint rows in host replay, agreeing on 159 pairs. The 52,240-byte catalog cost less than half the best lossless total of 109,980 bytes, with 15 of 20 individual jobs at half size or below. The nearest ordinary four-bit adapter got 129. The ordinary eight-bit version reproduced all 160 teacher decisions. The unrefined reversible four-bit grid got 132 by gaining three and losing one relative to the teacher. None of these conversions removes the need for the demonstrations.

At 2.591 s for all jobs on the Mac, the fit and conversions were cheap relative to collecting the observations. All 960 original field choices repeated on host within 0.000032 score error. The exact host row returned after 360 forced cancellation checks. A separate Node loader verified 400 reversible changes. This does not establish a GPU weight-edit benefit.

## Decision

Retain the example history as a strong ordinary alternative. The clear gain came from showing examples before the answer. A compressed correction on top added at most four complete decisions. Closing the gap in quality without carrying separate histories is now a concrete objective. Test [which jobs need examples](consult/PLAN.md) against retrieval and a [larger peer](giant/PLAN.md). The [balance issue](BALANCE.md) and familiar cases preclude qualification. No reserve was accessed.

Run `shasum -a 256 -c CACHE.sha256` and `python3 -B recount.py cache` here. Add `--rows /path/to/terminal.raw` to test the separate Node implementation on native words. The archive's `stream` directory includes GPU events and CPU alternatives in the combined grade. Only its base predictions came directly from the GPU. See [the original reproduction notes](PLAIN.md#reproduction) for the boundaries of the public record.
