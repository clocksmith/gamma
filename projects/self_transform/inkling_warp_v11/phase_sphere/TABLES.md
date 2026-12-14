# Fitting the magnitude-constrained direction of real Inkling adapters

All errors are Frobenius distances in physical weight units divided by the norm of the original unrounded adapter change, as percentages. The observer uses 20 fractional bits in code units and the gate widens the error bounds for that conversion. Addition, nearest phase rounding and direct repair retain the same factors. The nearest control rounds the continuous optimum, then repair matches the integer energy if possible. A dash marks a construction that failed at least one row.

| Site | Active | Add | Row bound | Nearest | Repaired | Turn | Turn / bound | Pair bound | Pair signed | Row signed oracle |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | 1 | 0.99325 | 2.08647 | 2.08666 | 2.08687 | 2.09097 | 1.00215 | 70.69698 | 99.40379 | 30.12238 |
| 17 | 2 | 1.25964 | 2.19285 | 2.19290 | 2.19352 | 2.19564 | 1.00127 | 70.55145 | 99.59073 | 34.92776 |
| 17 | 3 | 5.04951 | 5.35383 | 5.35308 | 5.35753 | 5.35899 | 1.00096 | 70.83451 | 99.91058 | 69.79451 |
| 17 | 4 | 3.86056 | 4.27168 | 4.27140 | 4.27504 | 4.27646 | 1.00112 | 70.75224 | 99.88342 | 63.10970 |
| 17 | 5 | 4.35453 | 4.70804 | 4.70885 | 4.71156 | 4.71281 | 1.00101 | 70.83239 | 99.90705 | 67.24660 |
| 17 | 6 | 3.54495 | 3.93827 | 3.93687 | 3.94139 | 3.94285 | 1.00116 | 70.70017 | 99.87034 | 60.25408 |
| 17 | 7 | 1.80507 | 2.55040 | 2.55029 | 2.55151 | 2.55400 | 1.00141 | 70.66601 | 99.74311 | 43.39764 |
| 17 | 8 | 4.67085 | 5.00363 | 5.00414 | 5.00781 | 5.00898 | 1.00107 | 70.81954 | 99.91064 | 69.14143 |
| 17 | 9 | 1.11894 | 2.24250 | 2.24246 | 2.24298 | 2.24544 | 1.00131 | 70.75817 | 99.47487 | 32.29129 |
| 23 | 1 | 0.77612 | 2.12005 | 2.11990 | 2.12025 | 2.12421 | 1.00197 | 70.67525 | 99.27502 | 28.21788 |
| 23 | 2 | 0.85245 | 2.02865 | 2.02835 | 2.02896 | 2.03060 | 1.00096 | 70.61756 | 99.40738 | 30.20043 |
| 23 | 3 | 4.35899 | 4.68673 | 4.68688 | 4.68972 | 4.69125 | 1.00096 | 70.79780 | 99.89024 | 66.32734 |
| 23 | 4 | 3.72119 | 4.12432 | 4.12411 | 4.12661 | 4.12772 | 1.00083 | 70.81014 | 99.87173 | 63.18794 |
| 23 | 5 | 3.75866 | 4.16613 | 4.16561 | 4.16873 | 4.16945 | 1.00080 | 70.79919 | 99.87540 | 62.76893 |
| 23 | 6 | 3.25744 | 3.66608 | 3.66535 | 3.66834 | 3.66934 | 1.00089 | 70.69226 | 99.84687 | 58.90932 |
| 23 | 7 | 1.29960 | 2.23749 | 2.23790 | 2.23799 | 2.24098 | 1.00156 | 70.64326 | 99.46454 | 36.16365 |
| 23 | 8 | 4.29370 | 4.65486 | 4.65485 | 4.65764 | 4.65840 | 1.00076 | 70.75248 | 99.90690 | 68.92214 |
| 23 | 9 | 0.57167 | 1.97655 | 1.97631 | 1.97668 | 1.97860 | 1.00104 | 70.65891 | 99.07907 | 24.50631 |
| 17 | 12 | 0.77739 | 1.99706 | 1.99678 | 1.99735 | 2.00139 | 1.00217 | 70.63951 | 99.33691 | 27.22997 |
| 17 | 126 | 0.76408 | 1.99799 | 1.99790 | 1.99823 | 2.00232 | 1.00217 | 70.63878 | 99.33716 | 27.06891 |
| 17 | 26 | 1.19440 | 2.16169 | 2.16147 | 2.16240 | 2.16469 | 1.00139 | 70.55274 | 99.58551 | 34.21918 |
| 23 | 12 | 0.56895 | 2.06652 | 2.06647 | 2.06663 | 2.06993 | 1.00165 | 70.62882 | 99.15248 | 24.95718 |
| 23 | 126 | 0.56537 | 2.07510 | 2.07539 | 2.07521 | 2.07847 | 1.00162 | 70.63152 | 99.15745 | 24.93676 |
| 23 | 26 | 0.83113 | 2.03269 | 2.03296 | 2.03293 | 2.03464 | 1.00096 | 70.62695 | 99.40596 | 30.00338 |

The row bound covers every integer vector with the correct total length. The pair bound constrains each adjacent pair separately. Signed controls can permute and change signs within individual pairs or over a complete row. The last six lines pool products before rounding. Source IDs follow the [public roster](../peft_live/README.md). A value such as 126 means the sum of releases 1, 2 and 6.

## Exactness and observed repairs

Rows per site total 2,304. Wrong length counts rows with any change in the integer sum of squares. Inverse misses count rows where the recovery procedure could not return the original words. Repaired and turn failures include every rejected construction. Turn adjustments count single-code movements used to satisfy the exact energy equation. Times in seconds include two passes and hash checks. The heavy checks for comparison methods were performed separately.

| Site | Active | Add wrong length | Nearest wrong length | Nearest misses | Repaired misses | Repaired failures | Turn failures | Turn adjustments | Install | Undo |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | 1 | 2304 | 2304 | 2133 | 2133 | 0 | 0 | 19,856 | 0.680 | 0.270 |
| 17 | 2 | 2304 | 2304 | 2156 | 2156 | 0 | 0 | 18,873 | 0.659 | 0.271 |
| 17 | 3 | 2304 | 2304 | 1777 | 1777 | 0 | 0 | 18,035 | 0.651 | 0.271 |
| 17 | 4 | 2304 | 2304 | 1879 | 1879 | 0 | 0 | 18,821 | 0.660 | 0.272 |
| 17 | 5 | 2304 | 2304 | 1847 | 1847 | 0 | 0 | 18,821 | 0.662 | 0.272 |
| 17 | 6 | 2304 | 2304 | 1904 | 1904 | 0 | 0 | 18,365 | 0.651 | 0.271 |
| 17 | 7 | 2304 | 2304 | 2106 | 2106 | 0 | 0 | 18,416 | 0.653 | 0.273 |
| 17 | 8 | 2304 | 2304 | 1827 | 1827 | 0 | 0 | 18,679 | 0.667 | 0.285 |
| 17 | 9 | 2304 | 2304 | 2138 | 2138 | 0 | 0 | 19,866 | 0.688 | 0.275 |
| 23 | 1 | 2304 | 2304 | 2150 | 2150 | 0 | 0 | 21,086 | 0.677 | 0.267 |
| 23 | 2 | 2304 | 2304 | 2183 | 2183 | 0 | 0 | 20,637 | 0.673 | 0.267 |
| 23 | 3 | 2304 | 2304 | 1695 | 1695 | 0 | 0 | 18,846 | 0.656 | 0.267 |
| 23 | 4 | 2304 | 2304 | 1793 | 1793 | 0 | 0 | 18,858 | 0.657 | 0.267 |
| 23 | 5 | 2304 | 2304 | 1757 | 1757 | 0 | 0 | 18,656 | 0.654 | 0.267 |
| 23 | 6 | 2304 | 2304 | 1784 | 1784 | 0 | 0 | 18,623 | 0.652 | 0.267 |
| 23 | 7 | 2304 | 2304 | 2046 | 2046 | 0 | 0 | 19,180 | 0.659 | 0.268 |
| 23 | 8 | 2304 | 2304 | 1766 | 1766 | 0 | 0 | 18,729 | 0.658 | 0.272 |
| 23 | 9 | 2304 | 2304 | 2220 | 2220 | 0 | 0 | 23,484 | 0.703 | 0.267 |
| 17 | 12 | 2304 | 2304 | 2211 | 2211 | 0 | 0 | 21,099 | 0.688 | 0.277 |
| 17 | 126 | 2304 | 2304 | 2202 | 2202 | 0 | 0 | 21,911 | 0.705 | 0.284 |
| 17 | 26 | 2304 | 2304 | 2151 | 2151 | 0 | 0 | 19,903 | 0.689 | 0.280 |
| 23 | 12 | 2304 | 2304 | 2227 | 2227 | 0 | 0 | 23,980 | 0.745 | 0.286 |
| 23 | 126 | 2304 | 2304 | 2239 | 2239 | 0 | 0 | 23,304 | 0.749 | 0.293 |
| 23 | 26 | 2304 | 2304 | 2169 | 2169 | 0 | 0 | 20,782 | 0.711 | 0.287 |

## Replacing one sum by another

Timings include undoing the source, recomputing the new field, preflight, commit and checks. Every recorded destination was compared with an independent installation from the original codes. The first three columns identify the matrices and active fields. All times are seconds.

| Site | From | To | Preflight | Write | Product, both passes | Recover, both passes | Fit, both passes | Total |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 17 | base | 1 | 0.331 | 0.327 | 0.024 | 0.000 | 0.629 | 0.668 |
| 17 | 1 | 12 | 0.467 | 0.465 | 0.054 | 0.232 | 0.641 | 0.942 |
| 17 | 12 | 126 | 0.478 | 0.473 | 0.067 | 0.232 | 0.648 | 0.962 |
| 17 | 126 | 26 | 0.469 | 0.469 | 0.069 | 0.233 | 0.631 | 0.948 |
| 17 | 26 | 6 | 0.466 | 0.464 | 0.062 | 0.238 | 0.625 | 0.940 |
| 17 | 6 | base | 0.133 | 0.128 | 0.024 | 0.232 | 0.000 | 0.271 |
| 23 | base | 1 | 0.351 | 0.346 | 0.025 | 0.000 | 0.666 | 0.707 |
| 23 | 1 | 12 | 0.500 | 0.525 | 0.063 | 0.256 | 0.701 | 1.036 |
| 23 | 12 | 126 | 0.516 | 0.510 | 0.078 | 0.238 | 0.704 | 1.037 |
| 23 | 126 | 26 | 0.496 | 0.471 | 0.083 | 0.233 | 0.646 | 0.980 |
| 23 | 26 | 6 | 0.458 | 0.454 | 0.057 | 0.231 | 0.618 | 0.922 |
| 23 | 6 | base | 0.133 | 0.129 | 0.025 | 0.231 | 0.000 | 0.272 |

## Predeclared checks

* exact passed in 18/18.
* near passed in 18/18.
* beats pair limit passed in 18/18.
* beats signed passed in 18/18.
* Completed 12/12 aggregate transitions.
* The joint numerical criterion passed.

Rounding against the claim, the largest upper bound on relative excess over the per-site optimum is 0.216%. Median standalone installation and removal were 0.659 s and 0.271 s. The turn changed 121,719,282 codes over the eighteen installations.

## Costs and scope

One site has 14,155,776 bytes of active codes and 9,216 of scales. A floating-point rank r pair has 21,504r bytes per projection in FP32. The observer and algorithm use binary64 factors for this test, or 43,008r bytes per site, with the original release data verified separately. A three-field transition needs all three factor pairs. No per-row angles or original code arrays persist for undo. The signed pair decoder uses 1,327,104 instruction bytes per site. The full signed oracle is given its permutation free.

The C turn uses 650,240 workspace bytes. A 32-row binary64 product or fixed-point field uses 786,432 bytes. Switching can hold two fields, temporary products and both 196,608-byte row tiles. This is in addition to the interpreter and numerical libraries. Total duration was 393.36 seconds. Peak RSS, including numerical fitting, auxiliary verifiers and in-memory source processing, was 686,948,352 bytes. No other language model layers were resident. No generations were scored.
