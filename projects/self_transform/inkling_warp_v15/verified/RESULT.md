# Checking proposed answers while reading a draft

**Every review matched the cached reviewer. Starting verification during reading saved 2.72% against the faster rival, below the 5% requirement.** Keep the result as a development measurement. The schedule learned no new rules and fixed none of the original errors.

## Same 64 drafts, same 52 correct reviews

On one AMD peer each draft ran under all three schedules in shuffled order. Each started from a private branch of the same cached role in a 3,000-token chat. The [first technical run](PRECISION.md) stopped when two full model scores differed. With the cache rounding repair the [three technical cases](receipts/repaired/score.json) passed, followed by [all 64 drafts](receipts/measured/score.json). All three schedules reproduced the original prompt history and all four logit hashes on each draft. The original chat and both earlier fact responses and logit hashes were restored. The 7,835,222,016-byte expert bank had the same digest before and after.

| Schedule | 64 reviews | Including shared costs | Warm median | Warm p95 |
|---|---:|---:|---:|---:|
| Ask one at a time | 359.21 s | 536.63 s | 5.601 s | 5.870 s |
| Verify after reading | 336.30 s | 513.72 s | 5.150 s | 6.087 s |
| Verify while reading when possible | 322.35 s | 499.77 s | 5.134 s | 6.058 s |

The common 177.43 s includes pipeline startup (46.60 s), program validation (0.87 ms), reading the chat (92.17 s), preparing the 1,072-token role (35.52 s) and restoring and checking the chat (3.14 s). Including the remaining 9.19 s of shared diagnostics in each total reduces the lead to 2.67%. The interleaved run took 1,204.47 s, plus 237.18 s for the repaired technical run and 201.95 s for the initial failed trial. None of these numbers prices an adaptation from user feedback.

The 6,758-byte file is an ordinary prompt and grammar. The two verification paths additionally invoke the same 65,357-byte checker on every draft. The two snapshots together occupied 574,947,328 bytes. Peak tracked allocation was 13,512,684,896 bytes and maximum sampled process RSS was 9,321,336,832 bytes. These measures can overlap. During one joined request the provider activity counter changed. All requests remain in the comparison. The live service used WebGPU 0.6.2 while the pinned research worker used 0.4.0.

## What limited the saving

The warm saving was 10.26% over one-at-a-time execution and 4.15% over the stronger alternative. Starting verification early saved 12.43 s on the 28 drafts it finished on the first attempt, 1.40 s on 20 retries and 0.12 s on 16 fallbacks. These groups are descriptive. Choosing first-attempt successes in advance would require information unavailable to the runtime. The schedule needed another 11.74 s across the 64 drafts to clear the [decision rule](PLAN.md). Subtracting the measured checker time from both speculative arms gives an estimated 2.81% overall benefit, still short.

All methods got 21 of 32 pairs fully right and 244 of 256 individual decisions right. The twelve mistakes were four on support, four on responsiveness, one on disclosure and three on completion. This compares three implementations of one ordinary reviewer on familiar examples. It provides no evidence of a lead over independently trained adapters, new tasks or a learned switching strategy.

## Reproduce offline

Use the [repaired worker and corrected visit count](PRECISION.md) for a device rerun. The [recorded events](receipts/measured/events.jsonl), [guard samples](receipts/measured/monitor.jsonl) and [breakdown](receipts/measured/detail.json) also support a local recount.

~~~sh
set -e
for part in FREEZE PRECISION EVIDENCE; do shasum -a 256 -c -s "$part.sha256"; done
worker=2881d14c7e5ed06de27f09f5a13e4947f4889183d3d0f2610ecbba9d00c9a105
for trial in repaired measured; do
  python3 -B role_count.py "receipts/$trial" "$worker" | cmp - "receipts/$trial/score.json"
done
python3 -B detail.py receipts/measured | cmp - receipts/measured/detail.json
~~~
