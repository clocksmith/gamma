# Two-byte numerical replay

One combination covers three matrices, 6,912 rows, 21,233,664 BF16 input words. Letters are [existing programs](../float_merge/PLAN.md). Native misses first convert the source and shift separately to the delivery type. Subtract misses use the FP32 displacement when adding and subtracting, rounding the merged value to the delivery type and the inverse result back to BF16. The index stream achieves exact restoration with the conventional outputs. The embedded alternative refuses any state with a negative minimum row margin.

Errors are percentages of the Euclidean movement intended by the FP32 reference. The last column reports the change in this error in percentage points. A dash means the entire combination failed the row condition. No partial error is scored.

## BF16 active

| Set | Native misses | Subtract misses | Index bytes | Bits needed | Worst spare bits | Failed rows | Conventional % | Embedded % | Difference |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C | 621,624 | 350,303 | 100,038 | 800,103 | -161 | 6,240 | 12.6899 | – | – |
| D | 428,827 | 240,000 | 67,682 | 541,258 | -150 | 5,859 | 15.4599 | – | – |
| H | 758,472 | 434,771 | 125,135 | 1,000,880 | -169 | 6,469 | 10.0165 | – | – |
| V | 701,579 | 400,708 | 114,950 | 919,400 | -151 | 6,362 | 10.7264 | – | – |
| CD | 756,769 | 433,544 | 124,604 | 996,633 | -160 | 6,500 | 10.0578 | – | – |
| CV | 888,615 | 517,571 | 149,911 | 1,199,076 | -206 | 6,635 | 8.0598 | – | – |
| HC | 922,726 | 537,118 | 155,849 | 1,246,588 | -186 | 6,648 | 7.8438 | – | – |
| HD | 829,446 | 479,292 | 138,503 | 1,107,822 | -187 | 6,544 | 8.6893 | – | – |
| HV | 954,056 | 558,804 | 162,328 | 1,298,421 | -209 | 6,677 | 7.3112 | – | – |
| VD | 850,565 | 494,861 | 143,511 | 1,147,888 | -227 | 6,550 | 8.0676 | – | – |
| CVD | 1,005,885 | 593,815 | 173,191 | 1,385,326 | -222 | 6,703 | 6.6937 | – | – |
| HCD | 979,909 | 575,184 | 167,462 | 1,339,487 | -221 | 6,695 | 7.1188 | – | – |
| HCV | 1,074,972 | 637,938 | 186,488 | 1,491,706 | -258 | 6,754 | 6.2291 | – | – |
| HVD | 1,036,848 | 614,313 | 179,487 | 1,435,690 | -244 | 6,707 | 6.3090 | – | – |
| HCVD | 1,150,545 | 688,998 | 202,307 | 1,618,250 | -296 | 6,755 | 5.5558 | – | – |

## FP16 active

| Set | Native misses | Subtract misses | Index bytes | Bits needed | Worst spare bits | Failed rows | Conventional % | Embedded % | Difference |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C | 12,932 | 12,137 | 4,611 | 36,688 | 3,011 | 0 | 1.6076 | 1.6157 | +0.0081 |
| D | 9,459 | 8,960 | 3,427 | 27,214 | 3,009 | 0 | 2.0756 | 2.0854 | +0.0098 |
| H | 16,370 | 15,082 | 5,805 | 46,237 | 3,006 | 0 | 1.2550 | 1.2642 | +0.0092 |
| V | 15,076 | 14,028 | 5,349 | 42,588 | 3,009 | 0 | 1.3516 | 1.3602 | +0.0086 |
| CD | 16,375 | 15,235 | 5,819 | 46,349 | 2,993 | 0 | 1.2588 | 1.2678 | +0.0091 |
| CV | 20,095 | 18,735 | 7,139 | 56,910 | 2,998 | 0 | 1.0092 | 1.0175 | +0.0083 |
| HC | 21,025 | 19,568 | 7,450 | 59,399 | 2,993 | 0 | 0.9807 | 0.9895 | +0.0088 |
| HD | 18,441 | 16,975 | 6,543 | 52,139 | 2,991 | 0 | 1.0874 | 1.0964 | +0.0090 |
| HV | 22,173 | 20,589 | 7,859 | 62,672 | 2,989 | 0 | 0.9147 | 0.9236 | +0.0089 |
| VD | 19,378 | 18,000 | 6,885 | 54,876 | 2,990 | 0 | 1.0092 | 1.0181 | +0.0089 |
| CVD | 24,102 | 22,266 | 8,515 | 67,912 | 2,966 | 0 | 0.8367 | 0.8456 | +0.0089 |
| HCD | 23,009 | 21,224 | 8,121 | 64,765 | 2,973 | 0 | 0.8901 | 0.8992 | +0.0090 |
| HCV | 26,214 | 24,348 | 9,246 | 73,763 | 2,966 | 0 | 0.7790 | 0.7877 | +0.0086 |
| HVD | 25,123 | 23,288 | 8,873 | 70,775 | 2,969 | 0 | 0.7886 | 0.7976 | +0.0090 |
| HCVD | 28,925 | 26,686 | 10,250 | 81,791 | 2,948 | 0 | 0.6947 | 0.7036 | +0.0089 |

## Effect on the active FP16 weights

Only a low bit can change. Error here is measured **from the conventional FP16 merge**, normalized by intended FP32 movement. The conventional and embedded error columns above can therefore differ by less than this value.

| Set | Changed low bits | Largest absolute error | Relative error % | Most bits in one row |
|---|---:|---:|---:|---:|
| C | 18,339 | 6.1035e-05 | 0.16365 | 41 |
| D | 13,508 | 6.1035e-05 | 0.20172 | 47 |
| H | 23,061 | 6.1035e-05 | 0.15216 | 43 |
| V | 21,197 | 6.1035e-05 | 0.15266 | 43 |
| CD | 23,158 | 6.1035e-05 | 0.15160 | 58 |
| CV | 28,231 | 6.1035e-05 | 0.12972 | 52 |
| HC | 29,687 | 6.1035e-05 | 0.13170 | 55 |
| HD | 25,939 | 6.1035e-05 | 0.14075 | 55 |
| HV | 31,309 | 6.1035e-05 | 0.12796 | 57 |
| VD | 27,187 | 6.1035e-05 | 0.13436 | 57 |
| CVD | 34,058 | 6.1035e-05 | 0.12328 | 74 |
| HCD | 32,266 | 6.1035e-05 | 0.12721 | 68 |
| HCV | 37,010 | 6.1035e-05 | 0.11624 | 73 |
| HVD | 35,503 | 6.1035e-05 | 0.11936 | 69 |
| HCVD | 41,166 | 6.1035e-05 | 0.11204 | 86 |

## Single-thread reference on Darwin arm64

All 100 transitions reached three direct reference hashes at a fixed address. The initial change took 466.011 ms. P99 uses nearest rank. Clock includes full SHA-256 of all three matrices before and after the change. The C call includes preflight, commit, clearing scratch and crossing the language boundary. Times of individual components do not add across quantiles.

| Milliseconds | Median | P99 | Maximum | Under 20 ms |
|---|---:|---:|---:|---:|
| Source check | 14.683 | 15.222 | 17.230 | 100 |
| Preflight | 432.973 | 466.585 | 469.362 | 0 |
| Commit | 434.055 | 471.267 | 491.627 | 0 |
| Whole C call | 870.185 | 935.508 | 961.102 | 0 |
| Destination check | 14.713 | 15.075 | 15.617 | 100 |
| Verified total | 899.599 | 965.703 | 990.797 | 0 |

The reference needed 67,216 bytes of reusable C workspace and 75,022,336 bytes peak process RSS, including Python. The live weights and the four factor payloads occupy 42,467,328 and 1,032,192 bytes respectively. The four framed files together contain 192 more bytes than their active factors. There are 48 expected hashes of 32 bytes before language object overhead. The test records timings and state IDs separately.
