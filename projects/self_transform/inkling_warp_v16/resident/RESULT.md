# Keep all Inkling experts accessible to the GPU

**On one AMD peer, keeping the same expert weights in GPU-readable buffers removed 5.54 TB of repeated queue uploads. The full 20-job run took 1,009 s after the change and 1,617 s before it. All 500 decisions matched.** The new layout needs 21.24 GB in tracked GPU allocations at peak. Any method using this worker can use the same placement. This is a practical improvement to the local baseline. Self-Transform remains at Rung 2.

[Plan](PLAN.md) · [How to build](BUILD.md) · [Direct recording](direct-history.zip) · [Two-job check](direct-practice.zip) · [Previous run](../branch/RESULT.md) · [Comparison](fulls.json) · [Detailed costs](direct-history-sizes.json) · [Learning curve](direct-history-curve.json)

## What changed on Jupiter

Both workers used one private Inkling 2 Mini checkpoint, one Reploid scheduler, the same 3,000-token chat and the same 16 pieces of owner feedback per job. They used 48 block visits per token and preserved all 128 experts per layer. Previously the GPU could read half the experts without help. On demand the host supplied packed rows for the rest. Now all the packed data is directly addressable. The two halves still contain 15,670,444,032 bytes together. The worker also collects route identities in batches for verification. Both changes are included in the timings.

The runs made 1,207,344 measured block visits apiece. Across those visits the staged worker queued 5,539,667,687,424 bytes of expert uploads. The second queued zero. This count excludes initial model loading and separately checked probes. It does not measure the GPU's memory reads, total memory traffic or energy.

| Recorded cost on the same AMD device | Half staged | All directly readable |
| --- | ---: | ---: |
| Peak tracked device buffers | 13,512,684,896 B | 21,235,000,656 B |
| Expert weights staged on host | 7,835,222,016 B | 0 B |
| Peak sampled worker RSS | 11,961,163,776 B | 3,823,218,688 B |
| Minimum sampled system memory available | 79.77 GB | 80.22 GB |
| Minimum sampled GPU translation table headroom | 83.48 GB | 75.76 GB |
| History buffers after feedback | 2,983,371,580 B | 2,983,371,580 B |
| Load, pipeline and first audit | 45.75 s | 49.39 s |
| Read original thread | 92.18 s | 61.80 s |
| Role | 2.04 s | 1.53 s |
| 320 requests including feedback | 1,013.37 s | 638.16 s |
| All 160 later requests | 364.14 s | 200.26 s |
| Median later request | 2.217 s | 1.231 s |
| 95th percentile later request | 2.585 s | 1.389 s |
| Median restore within a later request | 47.15 ms | 55.73 ms |
| 20 repeats including loop bookkeeping | 45.71 s | 25.12 s |
| One deleted job rebuilt and checked | 37.61 s | 20.28 s |
| Final chat restoration and fact checks | 2.89 s | 1.90 s |
| Worker including verification and cleanup | 1,617.33 s | 1,009.36 s |

These memory counters overlap on unified memory. Moving the staged bank accounts for most of the change in RSS. Total RAM savings cannot be inferred by adding the differences. A peer needs sufficient device allocation and storage binding capacity for the direct layout. This implementation has only been measured on Jupiter. The transfer to Orin uses the original staging policy.

The longest 16-request learning sequence for a job took 32.87 s in the direct worker, including ordinary answers. Its largest extra adaptation subtotal was 12.45 s. Verification inside history capture took 104.33 s. All restores together moved 237.11 GB of history and took 45.30 s. These costs are included. Rebuilding the 670-token job from its lesson still needed 19.36 s of reading. Faster expert access left a large difference between a warm switch and a cold start.

## What held and what is still open

The device returned identical raw choices, full logit hashes, captured observations, routes, learned score pairs, applied corrections, job records and histories. Both checksums for each job were identical. The replay of the 20 later requests, the two original fact probes, the restored thread and the expert audits passed. The worker released all live history. At the feedback boundary, ordinary answers got 243/320 and the auxiliary correction got 241. Later the scores were 128/160 and 132. Thus the correction still added just two correct requests over the full stream. The result covers a temporary branch on an unchanged chat.

Total measured time fell 37.59% and the time for all later requests fell 45.00%. The median warm restore itself took 8.58 ms longer. One service activity change occurred during a different request in each run. These were separate runs in a fixed order. Establishing a repeatable latency advantage requires interleaved replications. [Qwen 35B with examples](../giant/RESULT.md) still took less time on its 160 responses, 155.46 s, and scored 116. The model paths and lifecycle costs differ. The same development requests cannot settle a blinded comparison.

## Verification

Start in the parent directory. Use a new path per output. The private checks covered original observation bytes, files and job digests. The open reconstruction uses their committed hashes and the [development key](../rebuild_open.py). No existing reserve is needed.

```sh
python3 -B records.py open resident/direct-history.zip "$OUT"
python3 -B resident/verify_run.py receipts "$OUT" --truth "$KEY" --out "$REPORT"
cmp "$REPORT" "$OUT/audit.json"
python3 -B branch/measure.py receipts/queues/cache.zip resident/direct-history.zip "$KEY" "$COSTS"
cmp "$COSTS" resident/direct-history-sizes.json
python3 -B branch/trajectory.py receipts/queues resident/direct-history.zip "$KEY" "$CURVE"
cmp "$CURVE" resident/direct-history-curve.json
python3 -B resident/compare.py "$PAIRS"
cmp "$PAIRS" resident/fulls.json
```
