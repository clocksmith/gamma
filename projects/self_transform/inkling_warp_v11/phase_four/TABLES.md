# Full-rate four-coordinate movement

Each entry U / M counts changed words over all sixteen messages and all starts. For M, weight a start with j middle ternary positions by 2^j. Divide by the denominators for changes per four-bit message. Lower is better.

| Ternary coordinates | Label classes | Profiles | Denominators U / M | Minimum U / M | Mean U / M | Rotation table bytes |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 548 | 4 | 576 / 1024 | 1048 / 1776 | 1.819444 / 1.734375 | 18 |
| 3 | 6,718 | 10 | 864 / 2048 | 1514 / 3368 | 1.752315 / 1.644531 | 27 |
| 4 | 89,512 | 36 | 1296 / 4096 | 2213 / 6544 | 1.707562 / 1.597656 | 41 |

## Restricted optima

Powers use one generator per position. Free contributions allow each endpoint an independent choice. Each optimum minimizes the stated column separately. The unrestricted table above attains both minima at once.

| Decoder | 2 ternary | 3 ternary | 4 ternary |
|---|---:|---:|---:|
| Parity | 1152 / 2048 | 1728 / 4096 | 2592 / 8192 |
| Independent pairs | 1056 / 1792 | 1584 / 3584 | 2376 / 7168 |
| C16, powers | 1052 / 1784 | 1526 / 3416 | 2289 / 6832 |
| C8 × C2, powers | 1048 / 1776 | 1534 / 3440 | 2301 / 6880 |
| C4 × C4, powers | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| C4 × C2 × C2, powers | 1064 / 1824 | 1546 / 3504 | 2319 / 7008 |
| C2 × C2 × C2 × C2, powers | 1152 / 2048 | 1728 / 4096 | 2592 / 8192 |
| Conditional quarter turns, powers | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| Best abelian, powers | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| C16, free | 1052 / 1784 | 1526 / 3416 | 2289 / 6832 |
| C8 × C2, free | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| C4 × C4, free | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| C4 × C2 × C2, free | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| C2 × C2 × C2 × C2, free | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| Conditional quarter turns, free | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| Best abelian, free | 1048 / 1776 | 1518 / 3392 | 2277 / 6784 |
| Joint table | 1048 / 1776 | 1514 / 3368 | 2213 / 6544 |

## Enumeration counts

Ordered functions with the reference contributions normalized to identity, before arbitrary final relabeling. The free class includes the powers. Abelian groups use one placement of the ternary positions. The conditional product includes every such placement. The last column is the number of normalized representatives scored separately in the second program over the three shapes.

| Group | Two, powers / free | Three, powers / free | Four, powers / free | Representatives |
|---|---:|---:|---:|---:|
| C16 | 1,536 / 17,920 | 1,536 / 46,080 | 1,536 / 98,304 | 20,288 |
| C8 × C2 | 3,840 / 68,992 | 3,840 / 202,752 | 3,840 / 466,944 | 46,168 |
| C4 × C4 | 5,760 / 118,464 | 5,760 / 366,336 | 5,760 / 866,304 | 14,074 |
| C4 × C2 × C2 | 9,600 / 277,440 | 9,600 / 956,736 | 9,600 / 2,390,016 | 18,876 |
| C2 × C2 × C2 × C2 | 20,160 / 967,680 | 20,160 / 4,032,000 | 20,160 / 10,946,880 | 791 |
| Conditional quarter turns | 32,256 / 684,672 | 21,248 / 1,402,880 | 5,248 / 827,392 | 91,092 |

All three conditional tables together take 86 bytes with separate byte alignment. Explicit decoder lengths only. No model, site metadata, processor code, lookup acceleration or weight recovery data are included.
