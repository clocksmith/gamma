# Reading compressed expert weights in the shader

**All 500 paired decisions on Jupiter matched the previous GPU recording. The complete worker ran in 841.19 seconds, down from 1,009.36 seconds.** This improvement is available to ordinary Inkling prompts and adaptive methods alike. One run of each implementation cannot establish a repeatable speed ratio. Self-Transform remains at Rung 2.

[Plan and reconstruction](PLAN.md) · [Comparison](score.json) · [Earlier worker](../resident/RESULT.md) · [Two-job rehearsal](packed-practice.zip) · [Full recording](packed-full.zip)

The [change](kernel.py) reads packed expert values from aligned words, reconstructs signed magnitudes with bit operations and keeps the original multiply and reduction order. Both versions kept all 128 experts per layer directly accessible. Each ran 1,207,344 measured block visits without queuing additional expert uploads after loading. Peak tracked GPU buffers remained 21,235,000,656 B. The history buffers after corrections remained 2,983,371,580 B. These figures cover the recorded allocations and exclude unrelated host processes.

| Same 20 jobs, same AMD peer | Earlier shader | Packed reads |
| --- | ---: | ---: |
| Worker, from setup to verified recovery | 1,009.36 s | 841.19 s |
| Setup, including first model check | 49.39 s | 46.85 s |
| Read the 3,000-token conversation | 61.80 s | 41.12 s |
| Confirmations for 320 earlier answers | 176.35 s | 163.16 s |
| Longest sum of confirmation time for one job | 12.45 s | 11.31 s |
| All 160 later requests | 200.26 s | 161.20 s |
| Median later request | 1.231 s | 0.987 s |
| 95th percentile later request | 1.389 s | 1.102 s |
| Median warm restore inside a later request | 55.73 ms | 56.22 ms |
| Repeat requests | 25.12 s | 20.36 s |
| Removal | 1.90 s | 1.45 s |
| Cold reconstruction of job 1 | 20.28 s | 15.85 s |
| Peak sampled worker RSS | 3.82 GB | 3.84 GB |
| Later pairs correct, examples alone | 128/160 | 128/160 |
| Later pairs correct, examples plus correction | 132/160 | 132/160 |

Rows include overlapping intervals. The complete worker includes the first decisions, confirmation, repeats, history export, rebuilding a learned job, checks of conversation facts and final bank audit. There was one recorded provider activity change in each run. Warm restore did not improve. The 16.66% difference for the worker and 19.50% for the later requests are descriptive. The [larger model with examples](../giant/RESULT.md) previously took 155.46 s for its later requests and solved 116. This still leaves about 5.74 s on the later calls alone, with different execution paths and cost coverage. No claim of a matched end-to-end win follows.

Both predeclared time measures fell. The [comparison](../resident/compare.py) matched the raw answers, logits, observed state digests, routing, proposal scores, feedback, job files, history, reloaded lesson, restored chat and fact checks. The original local verification also read the raw model observations. The public archives carry their hashes. The run qualifies for interleaved testing, with no change to live services.

## Check the recordings

From the parent study directory use a new scratch directory. Python assertions must be enabled.

```sh
shasum -a 256 -sc nibble/RESULT.sha256
python3 -B rebuild_open.py "$WORK/open"
python3 -B records.py open nibble/packed-practice.zip "$WORK/small"
python3 -B nibble/audit.py "$WORK/small" "$WORK/small.json" --smoke
cmp "$WORK/small.json" "$WORK/small/audit.json"
python3 -B records.py open nibble/packed-full.zip "$WORK/full"
python3 -B nibble/audit.py "$WORK/full" "$WORK/full.json" --truth "$WORK/open/truth.json"
cmp "$WORK/full.json" "$WORK/full/audit.json"
python3 -B nibble/audit.py nibble/packed-full.zip "$WORK/score.json" --compare
cmp nibble/score.json "$WORK/score.json"
```
