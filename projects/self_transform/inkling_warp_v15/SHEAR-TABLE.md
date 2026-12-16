# Recombining output rows to choose an action and its fields

The model is given the correct preceding tokens. Path counts require every choice to be correct.

| Source | Bytes | Penalty | Current rank | Fit /192 | Validation /64 | Decisions /422 | Copy /143 | Loss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 0 | - | 0 | 56 | 16 | 340 | 138 | 0.80825 |
| native | 15,161 | 0.125 | 63 | 84 | 30 | 366 | 136 | 0.49566 |
| permuted | 15,161 | 0.125 | 63 | 87 | 29 | 365 | 136 | 0.48945 |
| random | 15,161 | 0.125 | 63 | 82 | 28 | 364 | 136 | 0.49475 |
| repeat | 15,161 | 0.125 | 63 | 82 | 27 | 363 | 136 | 0.49010 |
| static | 9,449 | 0.03125 | 64 | 93 | 29 | 368 | 136 | 0.48424 |
| context | 3,737 | 0.03125 | 0 | 89 | 29 | 367 | 136 | 0.48280 |

| Native against | Gained | Lost | Net |
|---|---:|---:|---:|
| base | 15 | 1 | 14 |
| permuted | 1 | 0 | 1 |
| random | 2 | 0 | 2 |
| repeat | 3 | 0 | 3 |
| static | 3 | 2 | 1 |
| context | 3 | 2 | 1 |

Best alternative context.
Free generation: stop
Native lead over every control of five or more: False

Maximum error from composing the rows in FP32 0.0000229. Stored trace 32,089,362 B. Total 776.80 s. Peak RSS 20,859,176 KiB.
All activation and reference hashes and both post-run checks agree. No reserve or live task contributes.
