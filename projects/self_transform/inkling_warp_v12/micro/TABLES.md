# Thirteen independent fits at 492 bytes

Eight known requests. Correct requires termination, parsing and agreement on 324 integer inputs for each function. Recovered includes answers after translation. A lost fact was correct before installation. Same output counts identical sequences, including the final token, compared with the 492-byte combined program.

| Method | Ended | Parse | Correct | Recovered | Lost facts | Same output | Misses |
|---|---:|---:|---:|---:|---:|---:|---|
| base | 8 | 0 | 0 | 8 | 0 | 7 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| block | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| sparse | 8 | 0 | 0 | 8 | 0 | 7 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| seed | 8 | 0 | 0 | 8 | 0 | 7 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| translation | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| phase | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| waves | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| combined | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| real | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| wide | 8 | 0 | 0 | 8 | 0 | 7 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| cross | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| adjacent | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| halves | 8 | 0 | 0 | 8 | 0 | 6 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| heads | 8 | 0 | 0 | 8 | 0 | 7 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| minus-phase | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| minus-waves | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| minus-both | 8 | 0 | 0 | 8 | 0 | 8 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |

## Fitting and serving

Each fit is charged the full cost of the shared initial gradient. Fit hits count next-token matches at 280 teacher-forced positions. Input is summed token count across the eight requests. Nodes counts distinct causal prefixes. Cache is the allocated history in bytes. Total is the wall clock for this evaluation arm including checks, excluding training.

| Method | Hits | Fit loss | Fit s | Input | Nodes | Prefill s | Output | Decode s | Cache B | Total s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| base | — | — | — | 568 | 437 | 18.66 | 272 | 23.00 | 565,446,096 | 75.55 |
| block | 252 | 0.261753 | 319.28 | 568 | 437 | 18.85 | 267 | 23.35 | 565,446,096 | 76.04 |
| sparse | 246 | 0.333363 | 319.56 | 568 | 437 | 18.60 | 272 | 23.05 | 565,446,096 | 75.54 |
| seed | 246 | 0.378383 | 320.48 | 568 | 437 | 18.75 | 272 | 23.34 | 565,446,096 | 75.89 |
| translation | 249 | 0.313027 | 326.54 | 568 | 437 | 18.63 | 267 | 23.19 | 565,446,096 | 75.64 |
| phase | 247 | 0.309820 | 328.40 | 568 | 437 | 18.72 | 267 | 23.25 | 565,446,096 | 75.78 |
| waves | 249 | 0.303587 | 329.19 | 568 | 437 | 18.69 | 267 | 23.06 | 565,446,096 | 75.71 |
| combined | 247 | 0.301070 | 330.46 | 568 | 437 | 18.56 | 267 | 23.14 | 565,446,096 | 75.69 |
| real | 248 | 0.301242 | 327.15 | 568 | 437 | 18.59 | 267 | 23.19 | 565,446,096 | 75.93 |
| wide | 248 | 0.279874 | 325.59 | 568 | 437 | 19.03 | 259 | 22.80 | 565,446,096 | 76.09 |
| cross | 247 | 0.294504 | 329.82 | 568 | 437 | 18.75 | 267 | 23.51 | 565,446,096 | 76.83 |
| adjacent | 247 | 0.296884 | 332.43 | 568 | 437 | 18.70 | 267 | 23.11 | 565,446,096 | 76.00 |
| halves | 251 | 0.297122 | 332.95 | 568 | 437 | 18.77 | 257 | 22.87 | 565,446,096 | 75.70 |
| heads | 250 | 0.298060 | 331.93 | 568 | 437 | 18.58 | 259 | 22.06 | 565,446,096 | 74.56 |
| minus-phase | — | — | — | 568 | 437 | 18.49 | 267 | 23.14 | 565,446,096 | 75.56 |
| minus-waves | — | — | — | 568 | 437 | 18.65 | 267 | 23.48 | 565,446,096 | 76.21 |
| minus-both | — | — | — | 568 | 437 | 18.88 | 267 | 23.09 | 565,446,096 | 76.46 |

## State changes

Install and removal are elapsed CPU milliseconds observed once per arm. In-place timing includes two scans and the two projection digests. Attaching a branch does not need those checks. The expanded bytes column counts the instruction arrays or resident FP32 factors, excluding payload, decoder, Python allocations and the shared sine table.

| Arm | Changed words | Expanded bytes | Install ms | Remove ms |
|---|---:|---:|---:|---:|
| block | — | 64,512 | 0.515 | 0.033 |
| sparse | — | 64,512 | 1.002 | 0.035 |
| seed | — | 64,512 | 1.177 | 0.030 |
| translation | 14,141,924 | 22,344 | 82.658 | 82.035 |
| phase | 14,140,811 | 22,344 | 105.011 | 111.734 |
| waves | 14,139,671 | 22,344 | 113.084 | 109.960 |
| combined | 14,141,066 | 22,344 | 115.813 | 121.339 |
| real | 14,140,776 | 22,344 | 109.998 | 103.292 |
| wide | 13,943,513 | 22,344 | 81.167 | 86.107 |
| cross | 14,141,100 | 22,344 | 120.899 | 130.677 |
| adjacent | 21,211,414 | 30,024 | 147.115 | 146.581 |
| halves | 21,211,324 | 30,024 | 141.893 | 150.832 |
| heads | 21,211,389 | 30,024 | 145.699 | 150.705 |
| minus-phase | 14,140,724 | 22,344 | 114.704 | 116.120 |
| minus-waves | 14,140,907 | 22,344 | 105.655 | 105.348 |
| minus-both | 14,141,924 | 22,344 | 83.606 | 90.479 |

## Earlier reference session

These used the same development requests in a separate process. The public teacher had additional training and the translator is a later control. The clocks come from that process. No paired latency comparison follows.

| Method | Native | Recovered | Lost facts | Input | Output | Generation s |
|---|---:|---:|---:|---:|---:|---:|
| base | 0 | 8 | 0 | 568 | 272 | 42.19 |
| syntax | 1 | 1 | 0 | 880 | 238 | 41.70 |
| shots | 8 | 8 | 0 | 3648 | 281 | 61.88 |
| teacher | 8 | 8 | 0 | 568 | 281 | 44.81 |
| rank4 | 8 | 8 | 1 | 568 | 281 | 41.21 |
| q2 | 8 | 8 | 0 | 568 | 281 | 42.13 |
| sibling | 8 | 8 | 0 | 568 | 281 | 41.56 |
| real | 8 | 8 | 0 | 568 | 281 | 41.14 |
| shift | 7 | 7 | 0 | 568 | 285 | 42.66 |

This compact session used 4744.56 seconds including shared setup. Peak process RSS was 27,521,768 KiB.

Combined superiority gate **failed**. Specific attribution to both terms **failed**.
