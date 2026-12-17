# Training on the saved examples gained at most two more correct answers

**With 16 confirmed examples per job, Inkling solved 128 of the 160 later requests. The best of six additional last-layer adapters reached 130, fixing five requests and spoiling three.** The two middle-tier comparisons got 128 and 124. Keep the examples as the ordinary alternative. The earlier [small reader](../CACHE.md) got 132 with those examples. All results are on open development jobs. The adapters ran in a host replay of physical observations.

[Plan](PLAN.md) · [How to fit](FIT.md) · [Approved files](allow-cache.json) · [Recording](trace-cache.zip) · [Individual decisions](replay-cache-one.json) · [Second process](replay-cache-two.json) · [Recount](summary-cache.json)

## Which jobs improved?

The same resident Inkling processed 20 jobs in mixed order. Each recommendation has to get both decisions right. A shared adapter applies to the last expert output projection for both questions. The activated alternative uses one adapter per question. Both have the same total rank in each size tier. All examples stay in history. The strongest additional adapter helped three jobs, hurt one and left 16 tied.

| Method and rank | Extra bytes per job | First /160 | Second /160 | Both /160 | Fixed / spoiled | Training votes /640 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Examples | 0 | 136 | 151 | 128 | — | — |
| Shared 2 | 13,968 | 138 | 151 | 130 | 5 / 3 | 638 |
| Shared 8 | 55,440 | 137 | 150 | 128 | 5 / 5 | 638 |
| Shared 32 | 221,328 | 137 | 148 | 126 | 4 / 6 | 636 |
| Activated 1 + 1 | 13,968 | 133 | 148 | 122 | 5 / 11 | 616 |
| Activated 4 + 4 | 55,440 | 135 | 148 | 124 | 6 / 10 | 638 |
| Activated 16 + 16 | 221,328 | 133 | 151 | 125 | 4 / 7 | 639 |

Rounding the trained factors to BF16 left the number of correct training votes unchanged in all six conditions. The best fit to earlier feedback got 639/640 and lost three later requests on balance. Of the six controls, only the smallest shared one improved on the baseline.

## What drives the second answer?

On the physical worker, changing only the first answer token changed the second choice on two of 160 requests. Both had an originally correct first decision. Forcing the correct first token on all 24 original first mistakes changed zero second decisions. Each replay follows its own first choice. No adapter changed a second decision through this choice, despite five to eleven first-choice changes per method.

This narrows the explanation for the gap between the 136 and 151 scores. Seeing a mistaken first label rarely determined the second answer here. The separate [order experiment](../position/PLAN.md) swaps the actual questions and their demonstrations. It is a different intervention.

## Costs and limits

* **GPU observations.** The Radeon worker took 2,008.37 s. The first 320 calls took 985.56 s before feedback handling. Recording and updating after answers took 294.72 s across the run. Per job, the first 16 answers with updates ranged from 61.65 to 65.77 s, median 64.15 s. Later originals took 507.08 s, the 20 repeats 63.47 s and recovery 2.89 s. The extra branch took 298.25 s within these timings. The provider activity counter changed on three requests. None was discarded.
* **Memory and recovery.** Peak tracked device buffers were 13.51 GB, peak stored history 7.00 GB and peak sampled process memory 15.70 GB. These counters can overlap. All repeats, the starting chat digest, both probes and the bank audits passed. The Mac reconstructed all 1,500 unmodified choices from 304,320,000 bytes of observations with zero changes. Maximum absolute score discrepancy was 0.0000344 or less against a 0.005 tolerance. The raw transfer is additional work outside the GPU and fitting clocks. The recording retains its hashes and the scores. Reconstructing the raw inputs requires the same model.
* **Preparation.** The host extracted only the first 320 feedback records into 129,843,200 bytes and a 92,747-byte index in 0.84 s. All six fits across 20 jobs took 8.26 and 8.16 s inside [two](train-cache-one.json) [processes](train-cache-two.json) on one CPU thread. Peak memory was under 459 MB per process. The slowest individual fit was 93.24 ms or less including write and verification. This meets the 60 s allowance for extra fitting alone. The complete first 16 answers with instrumentation already exceeded 60 s per job. Both processes produced the same 120 files and 10,542-byte approval list, [pinned before grading](https://github.com/clocksmith/gamma/commit/5725655669af0cc4271379d2161649ef4f720d6a).
* **Host evaluation.** The first replay used 148–184 ms per method for the 160 later answers and 20 repeats, including file load and removal checks. Both processes gave the same scores. These times exclude producing the activations. No on-device serving advantage or fresh qualification follows.

## Regime audit

Across the [plain](PLAIN.md) and example-conditioned trials, training coverage approached perfection while transfer varied from 102 to 130 correct. Increasing the byte allowance by a factor of almost sixteen did not resolve it. The 20 jobs leave 32 possible gains over the full history, so an eight-request gain fits the score range. Eight later items per job still give a noisy estimate. Stop varying ranks or rounding at this projection. First establish whether a different computation changes which meaningful examples the system gets right. Keep the strongest ordinary methods eligible. Previous reserves remain sealed.

## Reproduce

Run from the version directory. Use the public [development key](../rebuild_open.py) and new paths. Replaying the recorded decisions and checking the unmodified branches requires no GPU. Physical reproduction and full activation checks have [separate instructions](BUILD.md).

```sh
shasum -a 256 -c -s down/ALLOW-CACHE.sha256
python3 -B records.py open down/trace-cache.zip cache-observations
python3 -B down/check.py cache-observations receipts/queues/cache.json receipts/queues cache-events.json
python3 -B down/recount.py "$TRUTH" cache-score.json cache
cmp down/summary-cache.json cache-score.json
```
