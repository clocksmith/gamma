# One conversation for 20 recurring jobs

**Sharing the original chat cut retained history buffers from 6.42 to 2.98 GB and reproduced all 500 reference responses.** Worker memory fell by less. Peak sampled RSS went from 15.70 to 11.96 GB. GPU allocations were unchanged. Cold recovery remained expensive. This is a cache improvement on the open development exercise. Self-Transform stays at Rung 2.

[Plan](PLAN.md) · [Original history run](../CACHE.md) · [Run archive](amd-history.zip) · [Costs and changed answers](amd-history-sizes.json) · [Feedback over time](amd-history-curve.json) · [Practice](AMD.md)

## What the owner gets

One Reploid scheduler on a physical AMD peer switched among 20 jobs on one private Inkling checkpoint. Each job inherited the original 3,000-token chat and a 62-token role. It saved the changed key and value rows and its own recurrent state. Each query was advice on a temporary branch. A confirmation or correction changed that job's example history. No advice entered the original conversation.

The input, response scores, complete logit hashes, observation hashes, route order, 320 feedback histories and all 20 repeats matched the separate-snapshot reference. The original history digest and both fact checks with full score hashes returned after learning and again at release. Each physical expert audit matched the original bank digest. All history buffers were released. This run tested two facts on one unchanged chat. It did not test undo after appending a generated turn to the shared chat.

The 20 example files took 35,027 bytes together, from 1,603 to 1,873 bytes each. Writing and checking them took 1.72 ms. A separate pair of output corrections per job added 14,880 bytes each, or 297,600 bytes in all. The role definition, authorizations, resident checkpoint and live histories are separate. The files retain information from the examples.

### Can the file recover a job?

After the last repeat, the worker deleted the first job's warm history, kept the other 19 and reimported the first from its 1,768-byte example file. Rebuilding the exact 670-token suffix and checking the recovered state took **37.61 s**. Reading the file took 0.33 ms. The model spent 36.76 s reprocessing its examples. The existing output corrections remained available. This is one cold recovery. By comparison, loading a ready history took a median 47.15 ms across the later requests.

## Which decisions improved?

Both judgments on the same request must be correct. The adjustable outputs use the original first token when computing the second. They do not write back into the model. The next demonstration always uses the owner's two confirmed answers.

| Requests | Base | Four retrieved | All examples | All examples with both corrections |
|---|---:|---:|---:|---:|
| First request in each job, before any feedback | 16/20 | 16/20 | 16/20 | 16/20 |
| One to three previous examples | 37/60 | 34/60 | 35/60 | 38/60 |
| Four to seven | 52/80 | 59/80 | 60/80 | 56/80 |
| Eight to eleven | 58/80 | 60/80 | 65/80 | 62/80 |
| Twelve to fifteen | 60/80 | 70/80 | 67/80 | 69/80 |
| All 320 predictions before receiving feedback | 223 | 239 | 243 | 241 |
| Later requests without further feedback | 101/160 | 120/160 | 128/160 | 132/160 |
| All original requests, excluding repeats | 324/480 | 359/480 | 371/480 | 373/480 |

The four-example method uses fewer if fewer are available. Each row compares methods on identical requests. Comparing different rows also changes which requests were asked. The first 320 answers are chronological development observations. Only the final 160 entered the fixed later comparison. See [the class balance caveat](../BALANCE.md).

On the last 160 the two corrections fixed five joint answers, spoiled one and changed two that remained wrong. For example, in j20-02 the owner described a nine-inch strip that could turn sideways. Inkling correctly said to use one sheet. The correction incorrectly recommended splitting the design. Across the whole experience the two files yielded just two additional correct requests. Keep full examples as the reference. The [exploratory application fallback](../consult/FALLBACK.md) got 141/160 after looking at the outcomes. [Qwen 35B](../giant/RESULT.md) got 116 with examples and was faster.

## How much does it cost?

| Measured on Jupiter | Separate histories | Shared history and correction checks |
|---|---:|---:|
| Retained at feedback boundary | 6,416,138,240 B | 2,983,371,580 B |
| Peak retained during handoff | 7,003,406,336 B | 2,991,068,936 B |
| Peak sampled worker RSS | 15,702,745,088 B | 11,961,163,776 B |
| Peak tracked device buffers | 13,512,684,896 B | 13,512,684,896 B |
| Load and pipeline, including first audit | 47.61 s | 45.75 s |
| Original conversation | 92.23 s | 92.18 s |
| Common instruction | 2.39 s | 2.04 s |
| 320 requests with feedback | 1,075.44 s | 1,013.37 s |
| 160 later requests | 360.38 s | 364.14 s |
| Median later request | 2.200 s | 2.217 s |
| 20 repeats | 46.05 s | 45.71 s |
| Cold recovery | Not exercised | 37.61 s |
| Final chat restoration and probes | 2.89 s | 2.89 s |
| Full worker with checks and exit cleanup | 1,639.94 s | 1,617.33 s |

The shared figure includes 2,975,334,400 bytes of history images, 322,364 bytes of token IDs and 7,714,816 bytes of scratch after feedback. The old history count uses its recorded snapshot bytes. The reductions are 53.50% at that boundary and 57.29% at peak. Peak sampled process RSS fell 23.83%. The GPU uses unified memory. Do not add overlapping counters. Temporary GPU staging for history capture peaked at 24,870,912 bytes. Both workers retained the ordinary staged expert bank.

The 16 interactive turns per job took a median 50.37 s with all responses and updates, maximum 52.54 s. The largest extra adaptation subtotal per job was 15.47 s. The 320 feedback writes and updates took 250.94 s including validation. History capture took 80.28 s of which 74.05 s was integrity checking. Total restore time was 40.92 s. Both are included in the observed phases. Restores wrote 237.11 GB into device buffers. Logical expert uploads including the cold recovery but excluding unlogged probe traffic totaled 5.54 TB. The [next placement test](../resident/PLAN.md) addresses that cost for all methods.

Both service guards passed. The service activity counter changed during one original request in each run and one additional repeat in the separate-history run. The two workers did different verification and reimport work. No paired latency claim follows. All prior reserves remain closed.

## Recheck

Reconstruct the development key with [the open rebuild](../rebuild_open.py) and use fresh paths. The original worker additionally checked every private sample, correction file and example record before archival. The public audit uses the recorded hashes.

```sh
python3 -B records.py open branch/amd-history.zip "$OUT"
python3 -B branch/correct.py receipts "$OUT" --truth "$KEY" --out "$NEW"
cmp "$NEW" "$OUT/audit.json"
python3 -B branch/measure.py receipts/queues/cache.zip branch/amd-history.zip "$KEY" "$COSTS"
cmp "$COSTS" branch/amd-history-sizes.json
python3 -B branch/trajectory.py receipts/queues branch/amd-history.zip "$KEY" "$CURVE"
cmp "$CURVE" branch/amd-history-curve.json
```
