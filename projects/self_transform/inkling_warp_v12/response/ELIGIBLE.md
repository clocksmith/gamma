# Numeric coverage on the original Inkling attention outputs

Each site has 7,077,888 entries. An excluded pair contributes both words to the excluded count and energy. The energy denominator covers the full matrix. A percentage of available entries says nothing about observed accuracy.

| Layer | Pairing | Off grid | Untouched partners | Available pairs | Excluded % | Excluded energy % |
|---|---|---:|---:|---:|---:|---:|
| 11 | Adjacent | 3,397 | 3,397 | 3,535,547 | 0.09599 | 0.04566 |
| 11 | Split half | 3,397 | 3,395 | 3,535,548 | 0.09596 | 0.04477 |
| 11 | Across heads | 3,397 | 3,395 | 3,535,548 | 0.09596 | 0.04296 |
| 17 | Adjacent | 3,418 | 3,418 | 3,535,526 | 0.09658 | 0.04526 |
| 17 | Split half | 3,418 | 3,418 | 3,535,526 | 0.09658 | 0.04456 |
| 17 | Across heads | 3,418 | 3,418 | 3,535,526 | 0.09658 | 0.04614 |
| 23 | Adjacent | 3,629 | 3,625 | 3,535,317 | 0.10249 | 0.04439 |
| 23 | Split half | 3,629 | 3,629 | 3,535,315 | 0.10254 | 0.04419 |
| 23 | Across heads | 3,629 | 3,623 | 3,535,318 | 0.10246 | 0.03993 |

The largest excluded share of squared weight magnitude across all sites and geometries was 0.046136%. The predeclared review threshold was 10%.
