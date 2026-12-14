# What would fit using only parity observations?

The alphabet reports actual maxima up to three pairs. A message maps to a disjoint class containing at least the stated number of observable states. All counts concern the uniform all-start requirement. Encoding at most one move uses either coordinate or leaves both words unchanged.

| Pairs | Minimum class | Maximum messages | Choices with 0, 1, 2, 3 moves |
| ---: | ---: | ---: | --- |
| 1 | 2 | 2 | 4, 4, 0, 0 |
| 2 | 3 | 5 | 16, 48, 16, 0 |
| 3 | 4 | 16 | 64, 384, 384, 192 |

Each move count uses the fewest moves to encode one message from one start with the selected optimal-size code. The three-pair check visits all 1,024 combinations.

Current numerical payload is 52,441,117 bytes. Giving three-pair parity coding all 311,427,072 pairs and free framing gives 51,904,512 bytes. The difference is +536,605 bytes. The real framing uses 138 release bytes and the per-strip headers and origin tape below.

| Mask | Eligible pairs | Three-pair bytes | Headers | Origin | Deficit | Sites too small /120 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 311,036,598 | 51,839,433 | 523,488 | 47,703 | +1,173,013 | 120 |
| B | 311,125,369 | 51,854,228 | 523,488 | 106,601 | +1,217,116 | 120 |
| AB | 311,125,390 | 51,854,231 | 523,488 | 131,101 | +1,241,613 | 120 |
| C | 311,178,200 | 51,863,033 | 523,488 | 62,259 | +1,163,969 | 120 |
| AC | 311,178,277 | 51,863,046 | 523,488 | 94,587 | +1,196,284 | 120 |
| BC | 311,178,339 | 51,863,056 | 523,488 | 127,362 | +1,229,049 | 120 |
| ABC | 311,178,164 | 51,863,027 | 523,488 | 151,042 | +1,252,758 | 120 |

Each site comparison pools all its strips. A positive deficit already assumes perfect repacking. The exact layout can do no better. Actual state transitions are reported in [the main numerical comparison](../native_library/TABLES.md).

## Optimistic upper bounds for joint binary-coordinate codes

Each row allows independent blocks of at most the specified size at any mixture of lengths. The column for whole output bits includes all linear syndromes. The other column even allows fractional bits by packing nonbinary messages across blocks. Each decoder observes only both parities. The bounds grant every weight pair and no overhead. The recurrence is an upper bound, with no construction implied in the larger rows.

| Pairs per block | Minimum class bound at this length | Whole output bits, bytes | Arbitrary labels, bytes |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 38,928,384 | 38,928,384 |
| 2 | 3 | 38,928,384 | 45,194,454 |
| 3 | 4 | 51,904,512 | 51,904,512 |
| 4 | 7 | 51,904,512 | 51,904,512 |
| 5 | 10 | 51,904,512 | 51,949,347 |
| 6 | 14 | 51,904,512 | 53,136,105 |
| 7 | 19 | 51,904,512 | 54,230,264 |
| 8 | 26 | 53,526,528 | 54,982,488 |
| 9 | 35 | 53,526,528 | 55,669,999 |
| 10 | 47 | 54,499,737 | 56,233,619 |
| 11 | 63 | 56,623,104 | 56,703,489 |
| 12 | 84 | 56,623,104 | 57,119,867 |
| 16 | 267 | 57,094,963 | 58,244,901 |
| 24 | 2,675 | 59,238,845 | 59,389,591 |
| 32 | 26,728 | 59,690,188 | 59,966,664 |
| 48 | 2,666,950 | 60,463,234 | 60,544,375 |
| 64 | 266,093,896 | 60,825,600 | 60,833,288 |
| 128 | 26,370,238,453,770,048 | 61,220,706 | 61,266,658 |

Without changing the stream, this argument excludes independent blocks through 7 pairs for whole binary outputs and through 5 for arbitrary labels. Read the [proof and assumptions](PROOF.md) before using these limits. They are conditional on the observed feature and the payload size, and cannot rule out a better compressor.
