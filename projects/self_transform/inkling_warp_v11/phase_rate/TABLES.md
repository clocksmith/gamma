# Exact finite movement counts

Cost counts changed scalar words. Each pair allows zero or one change of one ordinal step, with both directions available on at least one axis at an interior point. Every payload must be achievable even at the corners. See [PROOF.md](PROOF.md) for the distribution and the treatment of the common random translation.

| Observations | Pairs | Payload bits | Minimum movement as a fraction | Mean | Worst mean over starts without translation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original XOR | 3 | 4 | 27/16 | 1.687500 | 1.687500 |
| Optimal parity | 3 | 4 | 13/8 | 1.625000 | 1.625000 |
| Optimal phase | 3 | 4 | 233/144 | 1.618056 | 1.750000 |
| Phase construction | 6 | 8 | 14687/5184 | 2.833140 | 2.867188 |
| Optimal linear parity | 6 | 8 | 761/256 | 2.972656 | 2.972656 |

The change from the best binary code on three pairs is 0.4274%. Against the best linear parity result for six pairs the change is 4.6933%. The nonlinear binary lower bound is 2.750000 on six pairs. Allowing both axes to move gives a weaker counting bound of 2.636719.

## Six-pair certificate

Of 3,838,380 multisets, 13,790 do not span the required kernel and 3,671,675 violate coverage. The remaining 152,915 fall into 30 of the 437 orbits. The checker evaluated 21,870 orientation vectors across feasible representatives. This counts cases before removing symmetry internal to each orbit. Plane labels are zero based. Costs are sums over all 256 messages.

| Six plane indices | Multisets | Best orientation | Equal best | Minimum movement sum |
| --- | ---: | ---: | ---: | ---: |
| 5, 6, 7, 7, 9, 13 | 10080 | 577 | 4 | 761 |
| 3, 3, 4, 7, 8, 13 | 5040 | 226 | 4 | 763 |
| 5, 6, 7, 8, 9, 13 | 5040 | 549 | 4 | 763 |
| 6, 6, 8, 10, 13, 19 | 10080 | 20 | 4 | 763 |
| 2, 6, 8, 10, 13, 19 | 3360 | 181 | 6 | 764 |
| 3, 4, 5, 7, 8, 13 | 1680 | 220 | 12 | 764 |
| 5, 5, 6, 7, 9, 13 | 20160 | 676 | 2 | 764 |
| 6, 6, 7, 10, 14, 19 | 3360 | 227 | 18 | 764 |
| 0, 4, 7, 9, 14, 19 | 3360 | 418 | 3 | 765 |
| 3, 4, 7, 9, 13, 14 | 2520 | 662 | 2 | 765 |
| 5, 5, 7, 8, 9, 13 | 10080 | 554 | 4 | 765 |
| 0, 0, 6, 10, 14, 19 | 3360 | 190 | 18 | 766 |
| 3, 4, 7, 8, 13, 14 | 630 | 74 | 64 | 766 |
| 5, 5, 6, 9, 10, 13 | 5040 | 136 | 4 | 766 |
| 5, 5, 7, 7, 9, 13 | 10080 | 581 | 8 | 766 |
| 0, 3, 4, 9, 10, 13 | 1260 | 553 | 8 | 767 |
| 3, 3, 4, 7, 7, 8 | 2520 | 551 | 16 | 767 |
| 0, 1, 2, 7, 8, 13 | 105 | 240 | 12 | 768 |
| 5, 5, 6, 9, 9, 13 | 10080 | 541 | 8 | 770 |
| 3, 4, 5, 7, 7, 8 | 5040 | 517 | 12 | 771 |
| 6, 6, 10, 10, 14, 19 | 1680 | 10 | 48 | 771 |
| 3, 3, 5, 7, 7, 8 | 10080 | 536 | 28 | 778 |
| 3, 3, 3, 7, 8, 13 | 1680 | 221 | 36 | 794 |
| 5, 5, 5, 7, 9, 13 | 10080 | 140 | 24 | 794 |
| 5, 6, 9, 9, 9, 13 | 5040 | 46 | 24 | 794 |
| 6, 6, 6, 10, 14, 19 | 1120 | 167 | 18 | 794 |
| 5, 5, 5, 9, 9, 13 | 3360 | 32 | 72 | 797 |
| 3, 4, 5, 7, 7, 7 | 1680 | 139 | 12 | 798 |
| 3, 3, 4, 7, 7, 7 | 5040 | 146 | 24 | 804 |
| 3, 3, 3, 7, 7, 7 | 280 | 28 | 576 | 832 |

## Selected twelve-bit kernel

The least significant two bits give the first pair. The first orientation in the search order breaking all remaining ties is used. Each word in the following decimal list represents one of sixteen possible differences within a single coset.

0, 3680, 3086, 622, 775, 3431, 3849, 361, 1211, 2779, 2229, 1749, 1980, 2524, 2994, 1490

Messages by minimum movement, in order from zero through six changes, are 1, 12, 60, 115, 56, 12, 0.
