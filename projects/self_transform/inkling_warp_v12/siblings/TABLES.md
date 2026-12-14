# Actual Inkling matrices, fixed random programs

The rank bound in the table is a lower bound. Where it equals 2048 it is exact. Rank 4 and 16 give the fractions of the squared change that the best approximations capture. Relative movement is the Frobenius norm of the change divided by the original norm. Excluded pairs remain untouched.

| Pair | Map | Layer | Excluded pairs | Changed weights | Rank bound | Stable rank | Rank 4 | Rank 16 | Movement |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|
| Sibling | Shift | 11 | 2,298 | 4,504,540 | 18 | 1.001 | 99.902% | 99.910% | 0.469% |
| Sibling | Shift | 17 | 2,247 | 4,523,048 | 19 | 1.001 | 99.906% | 99.914% | 0.415% |
| Sibling | Shift | 23 | 2,381 | 4,499,792 | 17 | 1.001 | 99.899% | 99.908% | 0.458% |
| Sibling | Turn and shift | 11 | 2,298 | 4,701,335 | 1994 | 7.360 | 15.492% | 19.995% | 1.272% |
| Sibling | Turn and shift | 17 | 2,247 | 4,712,895 | 1980 | 7.619 | 15.599% | 21.055% | 1.148% |
| Sibling | Turn and shift | 23 | 2,381 | 4,689,748 | 2006 | 8.494 | 12.509% | 15.196% | 1.342% |
| Sibling | Wave and shift | 11 | 2,298 | 4,712,268 | 1957 | 2.719 | 38.404% | 41.628% | 0.774% |
| Sibling | Wave and shift | 17 | 2,247 | 4,700,854 | 1971 | 3.247 | 32.505% | 36.350% | 0.747% |
| Sibling | Wave and shift | 23 | 2,381 | 4,700,591 | 1954 | 2.722 | 37.214% | 39.055% | 0.757% |
| Sibling | Turn, wave, shift | 11 | 2,298 | 4,712,830 | 2048 | 9.153 | 12.866% | 17.695% | 1.420% |
| Sibling | Turn, wave, shift | 17 | 2,247 | 4,712,929 | 2048 | 9.616 | 12.966% | 18.442% | 1.291% |
| Sibling | Turn, wave, shift | 23 | 2,381 | 4,712,667 | 2048 | 9.886 | 11.053% | 14.478% | 1.449% |
| Sibling | Real and shift | 11 | 2,298 | 4,711,953 | 2010 | 3.268 | 32.249% | 36.562% | 0.848% |
| Sibling | Real and shift | 17 | 2,247 | 4,712,418 | 2021 | 3.739 | 28.830% | 34.060% | 0.801% |
| Sibling | Real and shift | 23 | 2,381 | 4,689,222 | 1998 | 3.462 | 30.369% | 34.787% | 0.853% |
| Across | Shift | 11 | 2,298 | 4,504,546 | 18 | 1.001 | 99.905% | 99.912% | 0.469% |
| Across | Shift | 17 | 2,248 | 4,523,029 | 14 | 1.001 | 99.905% | 99.913% | 0.415% |
| Across | Shift | 23 | 2,383 | 4,499,787 | 14 | 1.001 | 99.900% | 99.909% | 0.458% |
| Across | Turn and shift | 11 | 2,298 | 4,701,310 | 1994 | 7.331 | 15.619% | 20.138% | 1.273% |
| Across | Turn and shift | 17 | 2,248 | 4,712,816 | 1980 | 7.684 | 15.422% | 20.713% | 1.151% |
| Across | Turn and shift | 23 | 2,383 | 4,689,681 | 2006 | 8.461 | 12.552% | 15.196% | 1.338% |
| Across | Wave and shift | 11 | 2,298 | 4,712,367 | 1957 | 2.725 | 38.276% | 41.472% | 0.775% |
| Across | Wave and shift | 17 | 2,248 | 4,700,897 | 1971 | 3.254 | 32.419% | 36.275% | 0.748% |
| Across | Wave and shift | 23 | 2,383 | 4,700,610 | 1954 | 2.748 | 36.925% | 38.860% | 0.760% |
| Across | Turn, wave, shift | 11 | 2,298 | 4,712,764 | 2048 | 9.133 | 13.016% | 17.818% | 1.423% |
| Across | Turn, wave, shift | 17 | 2,248 | 4,712,910 | 2048 | 9.580 | 13.015% | 18.784% | 1.286% |
| Across | Turn, wave, shift | 23 | 2,383 | 4,712,671 | 2048 | 9.881 | 10.976% | 14.222% | 1.447% |
| Across | Real and shift | 11 | 2,298 | 4,711,935 | 2010 | 3.251 | 32.405% | 36.640% | 0.847% |
| Across | Real and shift | 17 | 2,248 | 4,712,506 | 2021 | 3.877 | 27.727% | 33.657% | 0.815% |
| Across | Real and shift | 23 | 2,383 | 4,689,302 | 1998 | 3.520 | 29.749% | 34.321% | 0.860% |

## Complete transition time on one Mac CPU thread

The scalar path hashes the matrices before preflight and again after commit. All times include three matrices. The independently computed tensor references and direct reference states are outside the clock.

| Component | Median ms | p99 ms | Maximum ms |
|:--|--:|--:|--:|
| Prepare | 0.178 | 0.478 | 0.491 |
| Incoming hash | 29.672 | 32.204 | 43.905 |
| Preflight | 58.774 | 284.391 | 305.541 |
| Commit | 60.578 | 291.278 | 338.855 |
| Outgoing hash | 29.712 | 31.161 | 36.995 |
| Full change | 179.425 | 643.420 | 683.915 |

| Per-site steps | Count | Median ms | Maximum ms |
|--:|--:|--:|--:|
| 1 | 66 | 177.849 | 195.067 |
| 3 | 20 | 386.639 | 512.083 |
| 5 | 14 | 621.748 | 683.915 |

All 100 destinations matched. 0 finished under 20 ms. Three FP32 arrays hold 84,934,656 bytes. Three packets hold 12,276 bytes. The largest set of expanded call descriptors and arrays was 111,720 bytes. The process high-water mark was 322,650,112 bytes including Python, PyTorch, loading and detached reference calculations. Peak process memory is distinct from specialist storage. The initial and final site digests were both `bc571fffd7e9061347c136e88631b428aff60dd37b9eb4cb25852aac5f4724cc`.
