# Uniform lower bounds on relative error

The rank column is a certified minimum. All percentage columns are lower bounds on error in the entire projection, in Frobenius norm relative to the desired change. Values are rounded down. Every row uses identical absolute displacement at every entry. The last column allows a real rank-four change to round to the nearest Q16 code at each coordinate.

| Edit | Rank | Rank 1 | Rank 4 | Rank 8 | Rank 16 | Rank 64 | Rank 4, FP32 endpoints | Rank 4, Q16 rounding |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| translation | 1 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| coupling | 1536 | 51.43% | 48.81% | 46.53% | 43.09% | 28.38% | 48.81% | 45.84% |
| placebo | 1536 | 44.34% | 42.14% | 40.23% | 37.36% | 25.21% | 42.14% | 39.17% |

There are 2,242 active rows and 1,536 pairs per row. Each accepted program changes exactly 6,887,424 of 7,077,888 entries on the clean base. Relative to the starting projection, the displacement has norm 0.4849%. A large percentage of that small displacement can still be small relative to the weight matrix.

The two right columns answer separate questions. The first compares the difference of two rounded computation views to a real low-rank change. The second compares exact stored code changes after rounding a competing low-rank update once on the same fixed row grid.
