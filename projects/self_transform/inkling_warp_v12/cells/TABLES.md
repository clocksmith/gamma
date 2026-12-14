# Relearning which weights share a change

The first table measures a fraction of the squared change in three complete projections. All percentages use the same unrounded factor products. Aggregate rows give more weight to sites with larger changes. The fixed-band entry is a conservative upper bound on one step in the previous representation, with real shifts on every row and band.

## Public Hemlock adapter

| Site | Fixed-band ceiling | Singular two-bit | Refitted two-bit | Full rank one | Learned sibling | Ten-label shift |
|:--|--:|--:|--:|--:|--:|--:|
| 11 | 12.4073 | 54.0766 | 54.0808 | 69.1365 | 49.5906 | 51.9213 |
| 17 | 13.7707 | 47.8321 | 47.8376 | 60.7133 | 43.8434 | 45.7169 |
| 23 | 12.6668 | 64.8741 | 64.8758 | 81.8653 | 59.2361 | 62.0344 |
| All | 12.9371 | 56.0833 | 56.0870 | 71.1643 | 51.3295 | 53.6876 |

| Pairing | Shift | Turn | Waves | Combined | Three real | Ten-label shift | Combined minus shift (pp) | Closed ≥ half at each site |
|:--|--:|--:|--:|--:|--:|--:|--:|:--|
| sibling | 51.329328 | 51.329328 | 51.329457 | 51.329457 | 51.329468 | 53.687578 | 0.000129 | Yes |
| cross | 51.429170 | 51.429170 | 51.429447 | 51.429447 | 51.429468 | 53.692437 | 0.000277 | Yes |
| split | 51.461452 | 51.461452 | 51.461648 | 51.461648 | 51.461646 | 53.671801 | 0.000196 | Yes |
| adjacent | 51.403224 | 51.403224 | 51.403411 | 51.403411 | 51.403361 | 53.593013 | 0.000187 | Yes |

Best combined minus strongest compact comparison -4.6253 percentage points. One-point criterion missed.

## Three-site rank-four adapter

| Site | Fixed-band ceiling | Singular two-bit | Refitted two-bit | Full rank one | Learned sibling | Ten-label shift |
|:--|--:|--:|--:|--:|--:|--:|
| 11 | 13.0020 | 61.3668 | 61.3776 | 74.0467 | 58.4638 | 59.9022 |
| 17 | 11.0623 | 64.2846 | 64.3013 | 73.7693 | 61.9572 | 62.8606 |
| 23 | 13.0468 | 74.7050 | 74.7066 | 87.2270 | 70.4033 | 72.4026 |
| All | 12.2537 | 68.3396 | 68.3486 | 79.6858 | 65.0543 | 66.5256 |

| Pairing | Shift | Turn | Waves | Combined | Three real | Ten-label shift | Combined minus shift (pp) | Closed ≥ half at each site |
|:--|--:|--:|--:|--:|--:|--:|--:|:--|
| sibling | 65.054022 | 65.054022 | 65.054305 | 65.054305 | 65.054268 | 66.525608 | 0.000283 | Yes |
| cross | 64.238634 | 64.238634 | 64.238849 | 64.238849 | 64.238849 | 66.010333 | 0.000215 | Yes |
| split | 64.923957 | 64.923960 | 64.924195 | 64.924197 | 64.924174 | 66.552025 | 0.000240 | Yes |
| adjacent | 64.899209 | 64.899209 | 64.899446 | 64.899446 | 64.899440 | 66.470554 | 0.000236 | Yes |

Best combined minus strongest compact comparison -3.2943 percentage points. One-point criterion missed.

All 48 individually serialized images matched the independent evaluator. All 124 moves were checked including four five-step and four three-step removals. These are 48 programs on two different numerical targets, both for the same task.
