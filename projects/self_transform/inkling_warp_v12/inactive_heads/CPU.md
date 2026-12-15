# Changing three attention matrices on six CPU threads

Jupiter used an AMD Ryzen AI Max+ 395, six OpenMP threads and 16 AVX-512 lanes. Other work continued on the host. Every row represents one run of 100 verified changes. An oldest removal from ABC to BC uses five operations. Times are milliseconds. The 20 ms ceiling applies to every change in both orders. Register, enter from BF16 and return to BF16 are separate.

## Full integer grid

The [earlier representation](../integer_complex/README.md) modifies the low bits of some integer coordinates for recovery. The external version uses 197,624 bytes. These two versions have different active weight errors.

| Run | Under 20 | Median | p99 | Max | BC median | BC max | Register | Enter | Return |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 inside | 100 | 5.485 | 10.988 | 11.117 | 8.351 | 10.988 | 121.949 | 14.966 | 11.168 |
| 2 side | 100 | 5.306 | 8.644 | 12.796 | 8.094 | 12.796 | 91.326 | 10.513 | 9.647 |
| 3 side | 100 | 5.453 | 9.133 | 10.397 | 8.328 | 9.133 | 94.174 | 11.921 | 9.673 |
| 4 inside | 100 | 5.336 | 8.724 | 8.898 | 8.325 | 8.672 | 101.531 | 12.603 | 10.880 |

## Recovery in the third heads

The [mixed representation](README.md) uses unedited BF16 coordinates to carry recovery bits. Both versions expose identical effective weights. The index takes 131,396 bytes. The isolated index timing includes extra hash inputs. Only the [later model test](../head_service/AMENDMENT.md) matches those lengths.

| Run | Under 20 | Median | p99 | Max | BC median | BC max | Register | Enter | Return |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 masked | 100 | 6.301 | 11.513 | 12.210 | 9.280 | 12.210 | 96.243 | 10.193 | 10.574 |
| 1 index | 100 | 5.990 | 9.698 | 10.719 | 9.076 | 10.719 | 83.865 | 7.614 | 7.143 |
| 2 index | 100 | 6.296 | 9.858 | 9.894 | 9.018 | 9.894 | 84.211 | 9.767 | 7.421 |
| 2 masked | 100 | 5.945 | 9.426 | 9.449 | 9.099 | 9.449 | 85.195 | 8.014 | 9.308 |

## Direct product cost

Both readers agreed on all 96 products. The largest relative error against FP64 was 2.55e-07. Each time is a median across 24 site and state combinations after taking the median of three calls. Ratios are medians of paired masked times divided by index times. Below one favors masking.

| Order | Batch | Masked ms | Index ms | Ratio |
|---|---:|---:|---:|---:|
| 1 | 1 | 0.059 | 0.062 | 0.988 |
| 1 | 8 | 0.212 | 0.211 | 1.004 |
| 1 | 32 | 0.850 | 0.852 | 0.999 |
| 1 | 128 | 5.404 | 5.438 | 1.004 |
| 2 | 1 | 0.064 | 0.060 | 1.039 |
| 2 | 8 | 0.215 | 0.212 | 1.011 |
| 2 | 32 | 0.851 | 0.834 | 1.023 |
| 2 | 128 | 5.590 | 5.321 | 1.045 |

## Where time went

These are additional instrumented passes, excluded from the 20 ms decision. Mean and slowest refer to workers within a move, followed by medians across moves. Updates and leaf hashes overlap across threads. The tree column includes metadata. Cached assumes the index stays intact between endpoint checks. Its setup and final recheck are listed separately.

| Run | Wall | Workers | Update mean | Update slowest | Leaf mean | Leaf slowest | Tree | BC wall | BC update slowest | BC leaf slowest | Setup | Recheck |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 masked | 5.497 | 5.458 | 2.190 | 2.351 | 2.945 | 3.072 | 0.007 | 8.533 | 5.442 | 3.061 | 0.001 | 0.026 |
| 1 index | 5.293 | 5.195 | 2.159 | 2.235 | 2.931 | 3.048 | 0.064 | 8.553 | 5.468 | 3.048 | 0.000 | 0.091 |
| 1 cached | 5.281 | 5.246 | 2.154 | 2.255 | 2.933 | 3.054 | 0.007 | 8.470 | 5.389 | 3.053 | 0.075 | 0.086 |
| 2 index | 5.353 | 5.242 | 2.227 | 2.331 | 2.914 | 3.042 | 0.061 | 8.380 | 5.373 | 3.045 | 0.000 | 0.087 |
| 2 cached | 5.290 | 5.239 | 2.200 | 2.308 | 2.919 | 3.044 | 0.007 | 8.253 | 5.280 | 3.043 | 0.070 | 0.094 |
| 2 masked | 5.364 | 5.306 | 2.229 | 2.378 | 2.919 | 3.029 | 0.007 | 8.425 | 5.428 | 3.036 | 0.000 | 0.025 |

See the [timing protocol](CLOCK.md), [full-grid measurements](../integer_complex/measured.json) and [mixed measurements](measured.json). These are matrix and switching tests. They cannot measure total generation time.
