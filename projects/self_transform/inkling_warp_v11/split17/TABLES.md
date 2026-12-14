# Same total rank across three projections

The 25-update split fit got 25/48 decisions, 13/24 ordered pairs and 5/24 complete pairs on its fitting cases. Mean binary loss was 0.68771.

| Arm | Right /32 | Ordered /16 | Complete /16 | Right on unrelated /16 | Broken on unrelated |
|---|---:|---:|---:|---:|---|
| base | 16 | 7 | 1 | 15 | none |
| joint | 12 | 7 | 1 | 15 | none |
| drop_query | 16 | 8 | 1 | 15 | none |
| drop_output | 16 | 8 | 0 | 14 | keep-00 |
| recurrent_only | 17 | 8 | 1 | 15 | none |
| fp16 | 16 | 7 | 1 | – | – |
| q16 | 16 | 7 | 1 | – | – |
| icl4 | 16 | 8 | 5 | – | – |
| icl8 | 17 | 9 | 1 | – | – |
| ridge | 16 | 4 | 0 | – | – |
| contrast | 16 | 4 | 0 | – | – |
| role_ridge | 20 | 9 | 8 | – | – |
| role_contrast | 20 | 10 | 8 | – | – |
| focused | 16 | 7 | 1 | – | – |
| svd_lora | 16 | 9 | 0 | – | – |
| plain_lora | 14 | 6 | 3 | – | – |
| query | 17 | 6 | 1 | – | – |

Fit **fail**. Split criterion **fail**. Compared with all controls including retention **fail**. These are development cases.

Corrected compared with base — S2-val-0-0, S2-val-4-0.

Broken compared with base — S2-val-11-0, S2-val-12-0, S2-val-2-1, S2-val-4-1, S2-val-5-1, S2-val-6-0.

## Does the query step newly saturate the heads?

At each invocation there are 48 answer positions and 24 heads. Each intervention holds keys, biases, the sink and the input fixed at that invocation. The radial column measures the share of raw squared movement suppressed in the radial direction by the local derivative. Finite is the fraction reaching the output after the actual step. Total variation includes the sink.

| Fit | Pass | Already clamped | Entered | Left | Net change | Radial | Finite | Median total variation | Winner changed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| query_init | 1 | 480 | 0 | 0 | +0.000% | 9.115% | 73.762% | 0.407057 | 46.875% |
| query_init | 2 | 480 | 0 | 0 | +0.000% | 9.041% | 73.048% | 0.440962 | 55.642% |
| query_init | 3 | 480 | 0 | 0 | +0.000% | 7.628% | 78.102% | 0.500295 | 58.507% |
| query_final | 1 | 480 | 96 | 0 | +8.333% | 2.522% | 48.047% | 0.806358 | 78.819% |
| query_final | 2 | 480 | 96 | 0 | +8.333% | 2.229% | 48.542% | 0.768375 | 76.649% |
| query_final | 3 | 480 | 336 | 0 | +29.167% | 2.367% | 45.159% | 0.841907 | 81.684% |
| split_init | 1 | 480 | 0 | 0 | +0.000% | 10.053% | 72.976% | 0.312822 | 43.142% |
| split_init | 2 | 480 | 0 | 0 | +0.000% | 9.448% | 72.865% | 0.360917 | 50.000% |
| split_init | 3 | 480 | 0 | 0 | +0.000% | 7.543% | 78.348% | 0.416990 | 54.948% |
| split_final | 1 | 480 | 91 | 0 | +7.899% | 2.369% | 57.945% | 0.808285 | 76.910% |
| split_final | 2 | 480 | 96 | 0 | +8.333% | 2.202% | 55.549% | 0.835496 | 80.208% |
| split_final | 3 | 480 | 141 | 0 | +12.240% | 1.004% | 58.153% | 0.839805 | 83.333% |

The strong clamp prediction for the earlier one-percent query-only initialization was a **fail**. All three thresholds must hold in each pass. The [raw intervention data](records/local.jsonl) and [scores](records/verdict.json) cover both initial and fitted displacements.

Total CPU time elapsed 2556.5 s, training loop 2115.2 s. Peak RSS 30,909,500 KiB. The three FP32 adapters use 172,032 bytes in total, the same as each of the earlier two-site baselines.

## Which changes could a threshold recover?

Descriptive analysis of the 16 validation contrasts. A flip is any decision change from base. Common movement gives the percentage of squared margin displacement shared by the two subjects in a pair. The rest changes their relative gap. Ceiling allows a single common cutoff chosen with all the answers known. [Definition](REPLAY.md).

| Arm | YES /32 | Flips /32 | Common movement | Ordered /16 | Complete at zero | Ceiling |
|---|---:|---:|---:|---:|---:|---:|
| base | 30 | 0 | – | 7 | 1 | 5 |
| joint | 22 | 8 | 90.112% | 7 | 1 | 3 |
| drop_query | 28 | 2 | 90.449% | 8 | 1 | 4 |
| drop_output | 0 | 30 | 94.704% | 8 | 0 | 4 |
| recurrent_only | 29 | 3 | 79.824% | 8 | 1 | 4 |
