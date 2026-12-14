# Four commands per two BF16 weights

A value of one means the absolute cap of 1/256. Higher is better. The column marked fixed uses signs at the shell magnitudes. The optimal sign column uses the top square with no exchange. Every mean here weights distinct input states equally.

| State bits | States | Phase mean | Optimal sign mean | Fixed mean | Ratio to optimal signs | Phase minimum | Optimal sign minimum |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 22 | 4,194,304 | 0.51714692 | 0.016878236 | 0.0099742019 | 30.6399 | 0.339743 | 1.52588e-05 |
| 24 | 16,777,216 | 0.232303 | 0.0042203367 | 0.0040411792 | 55.0437 | 0.0357351 | 2.32831e-10 |
| 26 | 67,108,864 | 0.060892366 | 0.0010550842 | 0.0010550819 | 57.7133 | 1.78809e-06 | 5.42101e-20 |

The minimum is reported for each selected construction. The sum theorem concerns sorted prefixes. It does not establish that the last term of a prefix is optimal on its own.

| State bits | Encodes and inverses | Bytes for boundaries | Bytes expanded | Cutoff ties retained |
|---:|---:|---:|---:|---:|
| 22 | 16,777,216 | 1,176 | 60,932 | 2 |
| 24 | 67,108,864 | 992 | 60,932 | 1 |
| 26 | 268,435,456 | 936 | 60,932 | 4 |

## Starting weights on the 64 Inkling rows

64 rows fit an exponent slot of 6,912 bits. Another 147,456 bytes carry signs and mantissas. The fixed state field takes 202,752 bytes across the 64 rows. This leaves 18,432 bytes of commands inside 294,912 bytes of ordinary BF16 weights. Only activated and accepted representations are counted. The choice of code and its decoder must also be known.

Exponent lengths in bits range from 5,939 to 6,366, with median 6,095.0. The smallest unused portion on accepted rows is 546 bits. The exponents use 390,663 bits in total.

There are 73,066 distinct states in 73,728 positions. The public positional shuffle is fixed before observing their frequencies.

| Code | Mean over positions | Smallest observed | Best possible mean with free relabeling |
|---|---:|---:|---:|
| Quarter turns | 0.51737533 | 0.33974271 | 0.72389032 |
| Optimal signs | 0.016671652 | 1.5258789e-05 | 0.42093162 |
| Fixed signs at shell points | 0.0099682841 | 0 | — |

The fixed turn assignment achieved 1.22912 times the response of signs with free relabeling. With free relabeling on both sides the ratio is 1.71973. Neither free ordering is deployed. Neither uses evidence from a fitted task.

The uniform hundredfold gate is missed. The observed gate is missed. Neither can follow solely from the optimality theorem.

The full enumeration and row check took 29.96 seconds. Peak RSS was 114,507,776 bytes. These are verifier costs, not deployment times.
