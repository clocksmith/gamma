# Returning a half-precision projection to its initial bytes

Each trial edits one 2,304 by 3,072 projection. The first three columns of numbers give L2 error in the realized change divided by the norm of the unrounded low-rank product. Q16 measures the change from its own lattice base. That representation also incurs an initial rounding error.

| Layer | Three-step fit | Ordinary FP16 | Q16 | Injection | Ordinary drift | After snapping | Recovery bits | Extra bytes |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 11 | intake | 7.57259% | 3.25002% | 7.57390% | 28,552 | 53 | 90 | 20 |
| 11 | appeal | 7.42354% | 3.19024% | 7.42469% | 29,011 | 51 | 87 | 19 |
| 11 | release | 7.36515% | 3.16250% | 7.36653% | 29,251 | 59 | 110 | 22 |
| 17 | intake | 7.34260% | 3.35930% | 7.34405% | 29,637 | 59 | 123 | 24 |
| 17 | appeal | 7.41222% | 3.39366% | 7.41350% | 29,604 | 49 | 94 | 20 |
| 17 | release | 7.39390% | 3.37737% | 7.39528% | 29,560 | 71 | 130 | 25 |
| 23 | intake | 7.16435% | 2.86962% | 7.16588% | 31,130 | 75 | 132 | 25 |
| 23 | appeal | 7.19532% | 2.86872% | 7.19711% | 30,893 | 66 | 123 | 24 |
| 23 | release | 7.00054% | 2.82610% | 7.00211% | 31,338 | 61 | 128 | 24 |

Drift counts unequal final FP16 words. The injection and the side information method both restored every initial SHA-256. The side information method produced ordinary merged weights and included an eight-byte length per matrix. The injection changes the rounding rule, so the merged matrices differ. Snapping uses the nearest member of the promoted alphabet after subtracting in double.

| Layer | Fit | Injection changed | Different from ordinary | Tiny changes | Rounded shift zero | Change / base | Initial Q16 error / base |
|---|---|---:|---:|---:|---:|---:|---:|
| 11 | intake | 6,504,837 | 75,649 | 5,564,888 | 3,507 | 0.27383% | 0.00888% |
| 11 | appeal | 6,509,405 | 75,968 | 5,482,440 | 3,432 | 0.27883% | 0.00888% |
| 11 | release | 6,521,585 | 75,852 | 5,455,407 | 3,384 | 0.28114% | 0.00888% |
| 17 | intake | 6,529,501 | 77,235 | 5,492,192 | 3,013 | 0.28186% | 0.00945% |
| 17 | appeal | 6,521,437 | 76,415 | 5,468,820 | 3,281 | 0.27914% | 0.00945% |
| 17 | release | 6,507,436 | 77,033 | 5,481,047 | 3,627 | 0.28015% | 0.00945% |
| 23 | intake | 6,546,327 | 79,983 | 5,306,714 | 3,382 | 0.29039% | 0.00831% |
| 23 | appeal | 6,539,167 | 80,858 | 5,381,579 | 2,670 | 0.28921% | 0.00831% |
| 23 | release | 6,549,542 | 80,189 | 5,260,908 | 3,761 | 0.29519% | 0.00831% |

Tiny changes are nonzero real displacements below 2⁻¹⁴ in magnitude. All real changes were nonzero. A zero rounded shift leaves both zero signs and all other original FP16 bits intact. Total entries count repeated applications to each matrix.

* Entries 63,700,992
* Edited entries 58,729,237
* Entries differing from ordinary FP16 699,182
* Naive residual errors 268,976
* Snapped residual errors 544
* Recovery bytes over nine applications 203
* Worst relative displacement error 7.573903%
