# Numerical cost of keeping the inverse in binary16

Every intervention uses the original factors and a single authoritative projection. Squared cost uses units of 2⁻⁴⁸. Norm columns divide physical Euclidean error by the unrounded update norm. The first norm measures distance from the normally rounded result. The second measures error against the exact target accumulated in binary64. Each row maximum is an absolute norm in weight units. All timing columns report one-thread medians per projection, including preflight, writing and checks, in milliseconds.

**External** stores the missing origin data in a side stream. **Straight** uses binary choices on fixed pairs. **Pairs** and **phase** minimize word count on fixed and arbitrary pairings respectively. **Single** minimizes word count with no histogram. **Exchange** and **disjoint** rank by physical cost on all pairings and fixed pairs respectively. **Bit** uses the physical cost of single flips with no histogram. The denominator is all 42 matrices across three separate groups.

## Published query projections

The 16 matrices need 1,986 bytes for the external recovery index, packing across rows within each matrix. A win means the new exchange code perturbs the particular matrix less than the method in that row. A tie means equal squared cost.

| Method | Restored | Words | Squared cost | Disturbance | Update error | Peak row | Install ms | Undo ms | W/T/L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| external | 16 | 0 | 0 | 0.000000% | 4.516226% | 0 | 560.8 | 747.4 | 0/0/16 |
| straight | 16 | 15,754 | 6,356,860 | 0.014792% | 4.516250% | 1.236e-05 | 573.9 | 768.3 | 7/9/0 |
| pairs | 16 | 10,958 | 16,341,908 | 0.023717% | 4.516286% | 4.316e-05 | 576.5 | 769.7 | 7/9/0 |
| phase | 16 | 10,950 | 13,241,070 | 0.021349% | 4.516277% | 2.158e-05 | 635.6 | 845.3 | 7/9/0 |
| single | 16 | 5,463 | 152,439 | 0.002291% | 4.516226% | 7.629e-06 | 560.5 | 745.4 | 0/0/16 |
| exchange | 16 | 13,244 | 4,962,404 | 0.013070% | 4.516245% | 7.748e-06 | 621.0 | 815.0 | 0/16/0 |
| disjoint | 16 | 13,330 | 5,062,324 | 0.013200% | 4.516246% | 8.092e-06 | 624.6 | 805.5 | 6/10/0 |
| bit | 16 | 6,043 | 6,136 | 0.000460% | 4.516226% | 2.458e-07 | 566.7 | 750.1 | 0/0/16 |

On 8,342 of 8,524 ambiguous rows the exact worst-case cost on free positions equaled the lower bound allowing every position. On 226 rows it beat even the lower bound for a disjoint matching on all positions. These are full-class counts, distinct from the actual disturbances above.

| Source | Rank | Index B | Straight | Phase | Disjoint | Exchange | Bit | Sharp | Strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [q17-public-02](measured/q17-public-02.json) | 16 | 266 | 799,850 | 1,069,030 | 669,304 | 660,312 | 850 | [1272/1289](measured/q17-public-02.jsonl.gz) | 22 |
| [q17-public-03](measured/q17-public-03.json) | 32 | 2 | 2,432 | 2,432 | 2,432 | 2,432 | 7 | [15/15](measured/q17-public-03.jsonl.gz) | 0 |
| [q17-public-04](measured/q17-public-04.json) | 32 | 7 | 7,592 | 7,592 | 7,592 | 7,592 | 19 | [50/51](measured/q17-public-04.jsonl.gz) | 1 |
| [q17-public-05](measured/q17-public-05.json) | 32 | 6 | 4,226 | 4,226 | 4,226 | 4,226 | 19 | [40/41](measured/q17-public-05.jsonl.gz) | 0 |
| [q17-public-06](measured/q17-public-06.json) | 32 | 11 | 26,642 | 26,130 | 26,130 | 26,130 | 54 | [82/82](measured/q17-public-06.jsonl.gz) | 0 |
| [q17-public-07](measured/q17-public-07.json) | 32 | 188 | 485,880 | 630,346 | 411,950 | 406,990 | 607 | [982/995](measured/q17-public-07.jsonl.gz) | 11 |
| [q17-public-08](measured/q17-public-08.json) | 64 | 4 | 4,552 | 4,552 | 4,552 | 4,552 | 14 | [27/27](measured/q17-public-08.jsonl.gz) | 0 |
| [q17-public-09](measured/q17-public-09.json) | 16 | 352 | 1,243,334 | 2,602,152 | 976,872 | 950,056 | 1,076 | [1440/1468](measured/q17-public-09.jsonl.gz) | 39 |
| [q23-public-02](measured/q23-public-02.json) | 16 | 413 | 1,272,050 | 2,843,898 | 1,032,894 | 1,017,150 | 1,239 | [1571/1607](measured/q23-public-02.jsonl.gz) | 55 |
| [q23-public-03](measured/q23-public-03.json) | 32 | 2 | 3,112 | 3,112 | 3,112 | 3,112 | 5 | [14/14](measured/q23-public-03.jsonl.gz) | 0 |
| [q23-public-04](measured/q23-public-04.json) | 32 | 7 | 10,688 | 10,688 | 10,688 | 10,688 | 28 | [49/53](measured/q23-public-04.jsonl.gz) | 0 |
| [q23-public-05](measured/q23-public-05.json) | 32 | 7 | 5,866 | 5,866 | 5,866 | 5,866 | 23 | [48/48](measured/q23-public-05.jsonl.gz) | 0 |
| [q23-public-06](measured/q23-public-06.json) | 32 | 7 | 12,672 | 13,696 | 12,672 | 12,672 | 23 | [50/52](measured/q23-public-06.jsonl.gz) | 0 |
| [q23-public-07](measured/q23-public-07.json) | 32 | 188 | 426,174 | 489,582 | 370,486 | 369,974 | 587 | [1003/1025](measured/q23-public-07.jsonl.gz) | 8 |
| [q23-public-08](measured/q23-public-08.json) | 64 | 5 | 8,832 | 8,832 | 8,832 | 8,832 | 18 | [36/36](measured/q23-public-08.jsonl.gz) | 0 |
| [q23-public-09](measured/q23-public-09.json) | 16 | 521 | 2,042,958 | 5,518,936 | 1,514,716 | 1,471,820 | 1,567 | [1663/1721](measured/q23-public-09.jsonl.gz) | 90 |

Deployment passed. Physical objective passed. Choice of partners failed. Sharpness failed.

## Published output projections

The 18 matrices need 3,785 bytes for the external recovery index, packing across rows within each matrix. A win means the new exchange code perturbs the particular matrix less than the method in that row. A tie means equal squared cost.

| Method | Restored | Words | Squared cost | Disturbance | Update error | Peak row | Install ms | Undo ms | W/T/L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| external | 18 | 0 | 0 | 0.000000% | 3.188957% | 0 | 554.5 | 739.0 | 0/0/18 |
| straight | 18 | 30,300 | 7,513,560 | 0.012357% | 3.188981% | 1.087e-05 | 605.4 | 822.5 | 14/4/0 |
| pairs | 18 | 16,358 | 36,677,792 | 0.027301% | 3.189078% | 4.825e-05 | 609.4 | 834.5 | 13/5/0 |
| phase | 18 | 16,208 | 38,296,616 | 0.027897% | 3.189082% | 4.316e-05 | 838.4 | 1076.3 | 13/5/0 |
| single | 18 | 7,986 | 2,329,980 | 0.006881% | 3.188964% | 3.052e-05 | 557.5 | 741.2 | 0/0/18 |
| exchange | 18 | 23,360 | 5,168,216 | 0.010248% | 3.188974% | 6.743e-06 | 746.8 | 943.9 | 0/18/0 |
| disjoint | 18 | 23,702 | 5,351,558 | 0.010428% | 3.188975% | 7.008e-06 | 735.0 | 938.1 | 8/10/0 |
| bit | 18 | 9,904 | 9,976 | 0.000450% | 3.188958% | 2.23e-07 | 562.5 | 748.0 | 0/0/18 |

On 10,271 of 10,858 ambiguous rows the exact worst-case cost on free positions equaled the lower bound allowing every position. On 717 rows it beat even the lower bound for a disjoint matching on all positions. These are full-class counts, distinct from the actual disturbances above.

| Source | Rank | Index B | Straight | Phase | Disjoint | Exchange | Bit | Sharp | Strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [o17-public-01](measured/o17-public-01.json) | 16 | 474 | 970,050 | 4,734,188 | 684,294 | 656,030 | 1,237 | [1299/1372](measured/o17-public-01.jsonl.gz) | 98 |
| [o17-public-02](measured/o17-public-02.json) | 16 | 325 | 522,210 | 1,328,270 | 397,620 | 388,190 | 942 | [1194/1234](measured/o17-public-02.jsonl.gz) | 49 |
| [o17-public-03](measured/o17-public-03.json) | 32 | 5 | 2,952 | 2,440 | 2,440 | 2,440 | 14 | [31/32](measured/o17-public-03.jsonl.gz) | 0 |
| [o17-public-04](measured/o17-public-04.json) | 32 | 11 | 8,252 | 9,532 | 8,124 | 8,124 | 41 | [78/79](measured/o17-public-04.jsonl.gz) | 0 |
| [o17-public-05](measured/o17-public-05.json) | 32 | 5 | 3,368 | 3,624 | 3,368 | 3,368 | 15 | [38/38](measured/o17-public-05.jsonl.gz) | 0 |
| [o17-public-06](measured/o17-public-06.json) | 32 | 15 | 15,564 | 15,660 | 15,404 | 15,404 | 54 | [102/103](measured/o17-public-06.jsonl.gz) | 0 |
| [o17-public-07](measured/o17-public-07.json) | 32 | 152 | 175,130 | 221,366 | 148,724 | 147,284 | 504 | [787/806](measured/o17-public-07.jsonl.gz) | 14 |
| [o17-public-08](measured/o17-public-08.json) | 64 | 4 | 1,472 | 1,472 | 1,472 | 1,472 | 10 | [30/31](measured/o17-public-08.jsonl.gz) | 0 |
| [o17-public-09](measured/o17-public-09.json) | 16 | 378 | 615,190 | 2,076,124 | 468,234 | 456,082 | 975 | [1204/1251](measured/o17-public-09.jsonl.gz) | 61 |
| [o23-public-01](measured/o23-public-01.json) | 16 | 582 | 1,234,190 | 8,437,486 | 867,146 | 834,142 | 1,449 | [1248/1344](measured/o23-public-01.jsonl.gz) | 115 |
| [o23-public-02](measured/o23-public-02.json) | 16 | 537 | 952,340 | 4,553,264 | 702,872 | 680,260 | 1,382 | [1403/1483](measured/o23-public-02.jsonl.gz) | 101 |
| [o23-public-03](measured/o23-public-03.json) | 32 | 6 | 3,474 | 3,474 | 3,474 | 3,474 | 24 | [39/40](measured/o23-public-03.jsonl.gz) | 0 |
| [o23-public-04](measured/o23-public-04.json) | 32 | 10 | 11,452 | 9,532 | 9,276 | 9,276 | 41 | [70/72](measured/o23-public-04.jsonl.gz) | 0 |
| [o23-public-05](measured/o23-public-05.json) | 32 | 11 | 8,650 | 8,330 | 8,330 | 8,330 | 46 | [74/75](measured/o23-public-05.jsonl.gz) | 0 |
| [o23-public-06](measured/o23-public-06.json) | 32 | 18 | 11,748 | 14,364 | 11,228 | 11,228 | 75 | [122/124](measured/o23-public-06.jsonl.gz) | 0 |
| [o23-public-07](measured/o23-public-07.json) | 32 | 222 | 312,124 | 903,414 | 240,586 | 235,058 | 629 | [746/775](measured/o23-public-07.jsonl.gz) | 37 |
| [o23-public-08](measured/o23-public-08.json) | 64 | 5 | 5,320 | 5,320 | 5,320 | 5,320 | 20 | [34/34](measured/o23-public-08.jsonl.gz) | 0 |
| [o23-public-09](measured/o23-public-09.json) | 16 | 1025 | 2,660,074 | 15,968,756 | 1,773,646 | 1,702,734 | 2,518 | [1772/1965](measured/o23-public-09.jsonl.gz) | 242 |

Deployment passed. Physical objective passed. Choice of partners failed. Sharpness failed.

## Independently fitted output projections

The 8 matrices need 25,498 bytes for the external recovery index, packing across rows within each matrix. A win means the new exchange code perturbs the particular matrix less than the method in that row. A tie means equal squared cost.

| Method | Restored | Words | Squared cost | Disturbance | Update error | Peak row | Install ms | Undo ms | W/T/L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| external | 8 | 0 | 0 | 0.000000% | 0.485499% | 0 | 194.5 | 387.5 | 0/0/8 |
| straight | 8 | 201,956 | 242,590,796 | 0.016008% | 0.485762% | 3.815e-05 | 583.1 | 828.5 | 8/0/0 |
| pairs | 8 | 63,094 | 1,189,667,806 | 0.035449% | 0.486783% | 8.736e-05 | 586.0 | 829.1 | 8/0/0 |
| phase | 8 | 59,934 | 1,062,049,992 | 0.033494% | 0.486654% | 7.238e-05 | 1000.8 | 1313.3 | 8/0/0 |
| single | 8 | 24,305 | 191,140,529 | 0.014209% | 0.485706% | 6.995e-05 | 264.3 | 462.5 | 4/0/4 |
| exchange | 8 | 131,820 | 130,714,866 | 0.011751% | 0.485640% | 2.505e-05 | 1139.9 | 1290.5 | 0/8/0 |
| disjoint | 8 | 135,604 | 143,531,734 | 0.012313% | 0.485655% | 2.724e-05 | 1047.7 | 1205.5 | 8/0/0 |
| bit | 8 | 72,110 | 139,673 | 0.000384% | 0.485499% | 1.008e-06 | 555.1 | 727.0 | 0/0/8 |

On 7,928 of 14,468 ambiguous rows the exact worst-case cost on free positions equaled the lower bound allowing every position. On 4,879 rows it beat even the lower bound for a disjoint matching on all positions. These are full-class counts, distinct from the actual disturbances above.

| Source | Rank | Index B | Straight | Phase | Disjoint | Exchange | Bit | Sharp | Strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [o17-solo-S2-plain_lora](measured/o17-solo-S2-plain_lora.json) | 4 | 651 | 1,540,360 | 7,136,188 | 1,073,958 | 1,041,456 | 1,643 | [1379/1488](measured/o17-solo-S2-plain_lora.jsonl.gz) | 132 |
| [o17-solo-S2-svd_lora](measured/o17-solo-S2-svd_lora.json) | 4 | 6421 | 74,339,370 | 306,522,692 | 42,758,362 | 38,862,598 | 40,928 | [674/2303](measured/o17-solo-S2-svd_lora.jsonl.gz) | 1138 |
| [o17-solo-S4-plain_lora](measured/o17-solo-S4-plain_lora.json) | 4 | 482 | 967,816 | 3,786,164 | 713,800 | 689,120 | 1,258 | [1295/1359](measured/o17-solo-S4-plain_lora.jsonl.gz) | 85 |
| [o17-solo-S4-svd_lora](measured/o17-solo-S4-svd_lora.json) | 4 | 6741 | 85,245,466 | 334,567,518 | 49,318,976 | 44,443,250 | 48,744 | [600/2304](measured/o17-solo-S4-svd_lora.jsonl.gz) | 1165 |
| [o23-solo-S2-plain_lora](measured/o23-solo-S2-plain_lora.json) | 4 | 687 | 1,660,580 | 10,070,876 | 1,148,920 | 1,103,670 | 1,675 | [1215/1349](measured/o23-solo-S2-plain_lora.jsonl.gz) | 146 |
| [o23-solo-S2-svd_lora](measured/o23-solo-S2-svd_lora.json) | 4 | 5157 | 41,148,268 | 207,610,716 | 25,217,174 | 23,107,646 | 23,380 | [912/2301](measured/o23-solo-S2-svd_lora.jsonl.gz) | 1083 |
| [o23-solo-S4-plain_lora](measured/o23-solo-S4-plain_lora.json) | 4 | 458 | 1,022,648 | 5,144,580 | 718,264 | 686,698 | 1,122 | [981/1062](measured/o23-solo-S4-plain_lora.jsonl.gz) | 105 |
| [o23-solo-S4-svd_lora](measured/o23-solo-S4-svd_lora.json) | 4 | 4901 | 36,666,288 | 187,211,258 | 22,582,280 | 20,780,428 | 20,923 | [872/2302](measured/o23-solo-S4-svd_lora.jsonl.gz) | 1025 |

Deployment passed. Physical objective passed. Choice of partners failed. Sharpness failed.

## Resource ledger

The measured run used 933.45 seconds including 273.12 seconds for pinned data acquisition. The process high-water mark was 612,761,600 bytes on darwin. Every live matrix uses 14,155,776 bytes. Original decoded factors beside it cost 4 × rank × 5,376 bytes. The source alphabet is 17,408 bytes. The largest 64-row tile has 196,608 entries, with 1,572,864 bytes per binary64 array. The row lists, product work, integer counts, proofs, audit copies of tiles, verification, temporary serialization, CPU checkpoint conversion and environment have additional costs. No reversal reads an input matrix from storage. All recovery methods use unchanged factors. Reported timings exclude data acquisition and independent proof construction.
