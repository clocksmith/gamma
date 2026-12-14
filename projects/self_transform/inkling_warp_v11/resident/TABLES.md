# One resident CPU stream, three implementations

Each method answered the same 80 development decisions and ten unrelated questions. Each unrelated question appears once with all three specialists active and once at base. All numbers refer to the signed Q16 starting arrays. YES requires a strictly positive margin.

## Outcomes

| Implementation | Tasks /80 | Retention at base /10 | Retention active /10 | Lost from base | Tokens |
|---|---|---|---|---|---|
| FP32 branch | 40 | 10 | 5 | 5 | 9510 |
| I801 branch | 40 | 10 | 5 | 5 | 9510 |
| I801 in place | 40 | 10 | 5 | 5 | 9510 |

## Decision changes when merging

| Comparator | Newly correct indices | Newly wrong indices | Same answers | Faster blocks /10 | Time ratio | At least 5% faster |
|---|---|---|---|---|---|---|
| FP32 branch | none | none | pass | 4 | 1.00146 | fail |
| I801 branch | none | none | pass | 4 | 1.00141 | fail |

Indices use the committed 0–99 schedule. Ratios compare total charged time with the named branch. The combined parity and speed test is a **fail**.

## Timings over 100 decisions each

| Method | Load three once, median ms | Switching, s | Prepare inputs, s | Forward, s | Charged total, s | Projection work within forward, s | Extra branch within projection, s |
|---|---|---|---|---|---|---|---|
| FP32 branch | 0.5787 | 0.005 | 0.769 | 413.402 | 414.176 | 1.243 | 0.030 |
| I801 branch | 0.5564 | 0.030 | 0.770 | 413.398 | 414.198 | 1.224 | 0.029 |
| I801 in place | 0.4662 | 1.696 | 0.769 | 412.315 | 414.780 | 1.210 | absent |

Each call uses the entire 48-step model and reads the two answer logits. No token generation loop was timed. The branches pay their load and dispatch costs separately. Only the merged implementation pays a full SHA-256 audit in the charged switch time. Branch hashes are also checked for the experiment. The aggregate stream excludes three-program menu loading, which is timed once per block, and the separate reference construction.

## Switch latency in ms

| Method or part | p50 | p90 | p99 | Max |
|---|---|---|---|---|
| FP32 branch charged | 0.0598 | 0.0853 | 0.0970 | 0.1066 |
| FP32 branch prepare or preflight | 0.0090 | 0.0099 | 0.0113 | 0.0115 |
| FP32 branch join or commit | 0.0514 | 0.0766 | 0.0878 | 0.0952 |
| FP32 branch verification | 11.7430 | 12.4182 | 16.6573 | 18.3424 |
| FP32 branch with verification | 11.7982 | 12.4773 | 16.7308 | 18.4251 |
| I801 branch charged | 0.3168 | 0.4329 | 0.4701 | 2.2223 |
| I801 branch prepare or preflight | 0.2764 | 0.3745 | 0.3979 | 2.2179 |
| I801 branch join or commit | 0.0400 | 0.0587 | 0.0689 | 0.0722 |
| I801 branch verification | 11.7295 | 12.4019 | 16.5595 | 16.6234 |
| I801 branch with verification | 12.0357 | 12.8007 | 16.9612 | 17.0277 |
| I801 in place charged | 16.3934 | 18.5298 | 20.6914 | 23.4844 |
| I801 in place prepare or preflight | 3.9633 | 5.6780 | 7.2565 | 7.5152 |
| I801 in place join or commit | 0.7033 | 0.9607 | 1.3041 | 1.5446 |
| I801 in place verification | 11.6931 | 12.1802 | 15.8037 | 16.8134 |
| I801 in place with verification | 16.3934 | 18.5298 | 20.6914 | 23.4844 |

Both hashes matched on 100/100 merged transitions, including ten removals of A while B and C remained active. The base sentinel margin repeated exactly (-7.81340408). Verified transitions under 5 ms numbered 0/100. Under 20 ms numbered 95/100. The strict latency test is a **fail**.

## Which transitions cost time

| Source | Destination | n | p50 ms | p90 ms | p99 ms | Max ms |
|---|---|---|---|---|---|---|
| base | A | 10 | 17.8478 | 20.1984 | 20.6914 | 20.6914 |
| A | AB | 10 | 16.3588 | 16.4762 | 20.4651 | 20.4651 |
| AB | ABC | 10 | 16.3514 | 16.4214 | 20.5346 | 20.5346 |
| ABC | BC | 10 | 16.3586 | 16.7569 | 17.0547 | 17.0547 |
| BC | C | 10 | 16.3940 | 19.8156 | 23.4844 | 23.4844 |
| C | AC | 10 | 16.3834 | 17.8383 | 18.5298 | 18.5298 |
| AC | ABC | 10 | 16.4662 | 17.0246 | 17.8960 | 17.8960 |
| ABC | AB | 10 | 16.7972 | 17.0439 | 19.3099 | 19.3099 |
| AB | A | 10 | 16.4285 | 17.3324 | 18.7294 | 18.7294 |
| A | base | 10 | 16.3888 | 17.1234 | 19.8247 | 19.8247 |

## Timing by menu size

| k | Method | n | Forward p50 ms | Forward p90 ms | Four projection reads p50 ms | Charged total p50 ms |
|---|---|---|---|---|---|---|
| 0 | FP32 branch | 10 | 2082.4693 | 2204.1343 | 7.3143 | 2084.4865 |
| 0 | I801 branch | 10 | 2106.8035 | 2267.6857 | 7.4608 | 2108.7417 |
| 0 | I801 in place | 10 | 2115.9654 | 2292.3728 | 7.4774 | 2135.2613 |
| 1 | FP32 branch | 30 | 4600.8414 | 4830.0559 | 12.8449 | 4609.7222 |
| 1 | I801 branch | 30 | 4607.8128 | 4800.5626 | 12.7798 | 4616.6992 |
| 1 | I801 in place | 30 | 4567.2208 | 4787.7420 | 12.6182 | 4592.5278 |
| 2 | FP32 branch | 40 | 4728.1575 | 5100.2429 | 13.5972 | 4739.0319 |
| 2 | I801 branch | 40 | 4742.8529 | 5098.8162 | 13.1215 | 4752.3344 |
| 2 | I801 in place | 40 | 4729.3183 | 5071.7623 | 13.1497 | 4756.4923 |
| 3 | FP32 branch | 20 | 3593.0192 | 5003.8753 | 10.5434 | 3598.8269 |
| 3 | I801 branch | 20 | 3572.6985 | 5018.4138 | 12.1467 | 3579.8531 |
| 3 | I801 in place | 20 | 3537.1011 | 5014.8147 | 11.7626 | 3559.3255 |

Compare methods within the same row count. Different menu sizes see different requests. No extrapolation from the stress stream to running many queries for one switch.

## Deployment bytes

| Quantity | Bytes |
|---|---|
| Two quantized weight buffers | 28311552 |
| FP32 row scales | 18432 |
| Full clean weight backup during serving | 0 |
| Shared 96-row conversion tile | 1179648 |
| FP32 rank-four factors per specialist | 172032 |
| I801 packet including header and digest per specialist | 43104 |
| Three I801 packets | 129312 |
| I801 decoded mutable factor copy per merge | 43040 |
| Digest data for the seven distinct states including base | 448 |

The FP32 menu holds three adapters. When stacking, the joined branch holds an additional 172,032 bytes per active specialist. The packed branch expands those factors on dispatch, temporarily overlapping old and new active factors and the join. Python objects, temporary products, model activations and verification state are outside the specialist payloads. All three share the same implementation, tile and loaded model. The source checkpoint remains on disk.

## Preparation and peak memory

| Process | Wall seconds | Peak RSS GiB |
|---|---|---|
| Reference construction | 0.983 | 0.664 |
| Separate FP16 comparison | 22.058 | 0.153 |
| One resident model | 1267.241 | 19.377 |

Measured preparation inside the serving process used 18.857 s including the first warm forward (3236.6817 ms for the warm interval). The three reference packets took 3.464 ms to compile. Parameter fitting is separate in [the two-site comparison](../duel/TABLES.md).

## Separate FP16 matrix arithmetic

| Action | Canonical matches /100 | Different words after ten cycles | Maximum absolute drift at end | Median math ms | Median verification ms |
|---|---|---|---|---|---|
| Add and subtract | 3 | 2615064 | 0.00128173828 | 67.4657 | 11.4333 |
| Restore and re-merge | 100 | 0 | 0 | 131.9347 | 11.4019 |

Changes on the ten returns to base with incremental FP16 subtraction were 2615064, 2615064, 2615064, 2615064, 2615064, 2615064, 2615064, 2615064, 2615064, 2615064. The FP16 reference uses one rounding per update, with the backup arm reapplying active edits in canonical order. Its clean copy costs 28,311,552 bytes. Neither the FP16 timings nor the memory cost are lower bounds. No FP16 language accuracy is inferred here.
