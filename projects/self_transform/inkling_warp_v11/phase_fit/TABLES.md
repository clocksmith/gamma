# Optimizing the placement rule on observed Inkling histograms

Each number of changes below is the average over the 16 common shifts of the requested label. A through D correspond to releases 1, 2, 6 and 9. The floor is an integer certificate divided by 16. Fit is the price of an explicit decoder. Fixed is the original rule and Product has the best of all 14 groups by shape. The last column asks whether a saving of one million is feasible against Product.

| State | Floor | Fit | Fixed | Product | Fit saving | Maximum possible saving at most | Million |
|---|---|---|---|---|---|---|---|
| A | 225,293,368.1250 | 225,293,553.1875 | 225,496,378.7500 | 226,046,848.4375 | 753,295.2500 | 753,480.3125 | excluded |
| B | 243,976,371.9375 | 243,976,717.0625 | 244,059,055.4375 | 246,236,541.6250 | 2,259,824.5625 | 2,260,169.6875 | witness |
| AB | 244,054,064.1875 | 244,054,522.0625 | 244,136,871.5625 | 246,317,381.5625 | 2,262,859.5000 | 2,263,317.3750 | witness |
| C | 254,519,362.2500 | 254,523,861.8125 | 254,629,452.3125 | 257,374,475.4375 | 2,850,613.6250 | 2,855,113.1875 | witness |
| AC | 254,522,509.1875 | 254,526,023.9375 | 254,619,384.0000 | 257,420,171.3125 | 2,894,147.3750 | 2,897,662.1250 | witness |
| BC | 254,320,206.1250 | 254,321,282.8125 | 254,363,775.8125 | 257,335,855.1875 | 3,014,572.3750 | 3,015,649.0625 | witness |
| ABC | 254,401,455.3125 | 254,402,506.2500 | 254,445,289.8750 | 257,419,707.5000 | 3,017,201.2500 | 3,018,252.1875 | witness |
| D | 245,361,951.6875 | 245,362,284.3750 | 245,433,394.8125 | 247,736,646.5000 | 2,374,362.1250 | 2,374,694.8125 | witness |
| AD | 245,432,740.0000 | 245,433,054.7500 | 245,504,247.4375 | 247,807,690.3750 | 2,374,635.6250 | 2,374,950.3750 | witness |
| BD | 245,494,298.2500 | 245,494,781.6250 | 245,564,834.3125 | 247,870,780.3125 | 2,375,998.6875 | 2,376,482.0625 | witness |
| ABD | 245,555,758.9375 | 245,556,313.1250 | 245,626,517.1250 | 247,932,309.3125 | 2,375,996.1875 | 2,376,550.3750 | witness |
| CD | 255,710,859.6875 | 255,712,332.8125 | 255,744,516.4375 | 258,836,762.0625 | 3,124,429.2500 | 3,125,902.3750 | witness |
| ACD | 255,785,379.3750 | 255,786,729.8750 | 255,819,172.1250 | 258,911,132.2500 | 3,124,402.3750 | 3,125,752.8750 | witness |
| BCD | 255,849,050.7500 | 255,850,448.1250 | 255,882,606.6250 | 258,976,282.0000 | 3,125,833.8750 | 3,127,231.2500 | witness |
| ABCD | 255,910,381.0625 | 255,912,008.4375 | 255,944,188.5000 | 259,038,869.0625 | 3,126,860.6250 | 3,128,488.0000 | witness |

## Bounds and reuse

For the first two columns, excess is an upper bound as a percentage of the optimum. A different rule can be chosen on each row. The last two columns instead apply the **same 86 bytes** learned on A to every distribution. A positive saving means the new rule used fewer changes than Fixed.

| State | Fixed excess | Fit excess | Open gap | Learned on A | Saved vs fixed |
|---|---|---|---|---|---|
| A | 0.090109% | 0.000082% | 185.0625 | 225,293,553.1875 | 202,825.5625 |
| B | 0.033890% | 0.000141% | 345.1250 | 243,979,092.0000 | 79,963.4375 |
| AB | 0.033930% | 0.000188% | 457.8750 | 244,057,325.4375 | 79,546.1250 |
| C | 0.043254% | 0.001768% | 4,499.5625 | 254,565,986.3125 | 63,466.0000 |
| AC | 0.038061% | 0.001381% | 3,514.7500 | 254,561,693.5000 | 57,690.5000 |
| BC | 0.017132% | 0.000423% | 1,076.6875 | 254,335,053.4375 | 28,722.3750 |
| ABC | 0.017230% | 0.000413% | 1,050.9375 | 254,416,318.5625 | 28,971.3125 |
| D | 0.029117% | 0.000136% | 332.6875 | 245,363,763.3125 | 69,631.5000 |
| AD | 0.029135% | 0.000128% | 314.7500 | 245,434,664.3125 | 69,583.1250 |
| BD | 0.028732% | 0.000197% | 483.3750 | 245,495,960.8750 | 68,873.4375 |
| ABD | 0.028816% | 0.000226% | 554.1875 | 245,557,497.6875 | 69,019.4375 |
| CD | 0.013162% | 0.000576% | 1,473.1250 | 255,725,199.6875 | 19,316.7500 |
| ACD | 0.013211% | 0.000528% | 1,350.5000 | 255,800,468.9375 | 18,703.1875 |
| BCD | 0.013115% | 0.000546% | 1,397.3750 | 255,863,239.7500 | 19,366.8750 |
| ABCD | 0.013211% | 0.000636% | 1,627.3750 | 255,924,882.2500 | 19,306.2500 |

## The three fitted pieces

The number denotes the count of ternary axes. The link gives the full conditional program and dual certificate. LP and MIP statuses are the numerical solver status or a dash when skipped. Only independent integer checks can close a gap.

| State | Shape | Choice | LP | MIP | Gap | Bytes | Solve s |
|---|---|---|---|---|---|---|---|
| [A](prices/t2-state01.json) | 2 | restricted | 0 | 0 | 20.6875 | 18 | 0.020 |
| [B](prices/t2-state02.json) | 2 | restricted | 0 | 0 | 87.1875 | 18 | 0.014 |
| [AB](prices/t2-state03.json) | 2 | linear | 0 | — | 0.0000 | 18 | 0.003 |
| [C](prices/t2-state04.json) | 2 | linear | 0 | — | 0.0000 | 18 | 0.002 |
| [AC](prices/t2-state05.json) | 2 | linear | 0 | — | 0.0000 | 18 | 0.002 |
| [BC](prices/t2-state06.json) | 2 | restricted | 0 | 0 | 53.6875 | 18 | 0.014 |
| [ABC](prices/t2-state07.json) | 2 | linear | 0 | — | 0.0000 | 18 | 0.002 |
| [D](prices/t2-state08.json) | 2 | restricted | 0 | 0 | 0.1875 | 18 | 0.011 |
| [AD](prices/t2-state09.json) | 2 | restricted | 0 | 0 | 96.5625 | 18 | 0.020 |
| [BD](prices/t2-state10.json) | 2 | restricted | 0 | 0 | 79.4375 | 18 | 0.014 |
| [ABD](prices/t2-state11.json) | 2 | restricted | 0 | 0 | 75.8125 | 18 | 0.017 |
| [CD](prices/t2-state12.json) | 2 | linear | 0 | — | 0.0000 | 18 | 0.002 |
| [ACD](prices/t2-state13.json) | 2 | linear | 0 | — | 0.0000 | 18 | 0.003 |
| [BCD](prices/t2-state14.json) | 2 | linear | 0 | — | 0.0000 | 18 | 0.002 |
| [ABCD](prices/t2-state15.json) | 2 | linear | 0 | — | 0.0000 | 18 | 0.002 |
| [A](prices/t3-state01.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.030 |
| [B](prices/t3-state02.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.023 |
| [AB](prices/t3-state03.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.025 |
| [C](prices/t3-state04.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.031 |
| [AC](prices/t3-state05.json) | 3 | symmetry | 0 | 0 | 0.1875 | 27 | 0.143 |
| [BC](prices/t3-state06.json) | 3 | symmetry | 0 | 0 | 0.2500 | 27 | 0.411 |
| [ABC](prices/t3-state07.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.024 |
| [D](prices/t3-state08.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.024 |
| [AD](prices/t3-state09.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.024 |
| [BD](prices/t3-state10.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.023 |
| [ABD](prices/t3-state11.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.029 |
| [CD](prices/t3-state12.json) | 3 | symmetry | 0 | 0 | 0.1875 | 27 | 0.209 |
| [ACD](prices/t3-state13.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.024 |
| [BCD](prices/t3-state14.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.023 |
| [ABCD](prices/t3-state15.json) | 3 | symmetry | 0 | — | 0.0000 | 27 | 0.029 |
| [A](prices/t4-state01.json) | 4 | restricted | 0 | 0 | 164.3750 | 41 | 4.091 |
| [B](prices/t4-state02.json) | 4 | restricted | 0 | 0 | 257.9375 | 41 | 5.384 |
| [AB](prices/t4-state03.json) | 4 | restricted | 0 | 0 | 457.8750 | 41 | 6.522 |
| [C](prices/t4-state04.json) | 4 | restricted | 0 | 0 | 4,499.5625 | 41 | 8.701 |
| [AC](prices/t4-state05.json) | 4 | restricted | 0 | 0 | 3,514.5625 | 41 | 9.123 |
| [BC](prices/t4-state06.json) | 4 | restricted | 0 | 0 | 1,022.7500 | 41 | 7.938 |
| [ABC](prices/t4-state07.json) | 4 | restricted | 0 | 0 | 1,050.9375 | 41 | 8.324 |
| [D](prices/t4-state08.json) | 4 | symmetry | 0 | 0 | 332.5000 | 41 | 6.197 |
| [AD](prices/t4-state09.json) | 4 | restricted | 0 | 0 | 218.1875 | 41 | 3.962 |
| [BD](prices/t4-state10.json) | 4 | restricted | 0 | 0 | 403.9375 | 41 | 5.317 |
| [ABD](prices/t4-state11.json) | 4 | restricted | 0 | 0 | 478.3750 | 41 | 7.050 |
| [CD](prices/t4-state12.json) | 4 | restricted | 0 | 0 | 1,472.9375 | 41 | 7.524 |
| [ACD](prices/t4-state13.json) | 4 | restricted | 0 | 0 | 1,350.5000 | 41 | 8.444 |
| [BCD](prices/t4-state14.json) | 4 | restricted | 0 | 0 | 1,397.3750 | 41 | 8.682 |
| [ABCD](prices/t4-state15.json) | 4 | restricted | 0 | 0 | 1,627.3750 | 41 | 8.702 |

Training took 107.781 seconds in one CPU process with peak RSS of 741,294,080 bytes. This excludes the independent certificate checker. No new model evaluation was involved.

## Gates

| Gate | Result |
|---|---|
| Million on A | excluded |
| Fixed within 0.25% everywhere | True |
| Fit within 0.25% everywhere | True |
| Strict savings on all fourteen other distributions with A alone | True |
| Number of states with zero gap | 0 |
