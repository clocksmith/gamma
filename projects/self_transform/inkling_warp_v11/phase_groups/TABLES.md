# Independent coordinate products into a group of order sixteen

Every extension row has a checked isomorphism to a representative. Indices start at zero. Groups 0–5 use the previous numbering. The others appear as new types in the index-two construction.

| Order | Extensions | Distinct groups |
| --- | --- | --- |
| 2 | 1 | 1 |
| 4 | 2 | 2 |
| 8 | 16 | 5 |
| 16 | 184 | 14 |

## Label cost over all four-bit commands

U counts each physical starting point once. M doubles the multiplicity of the middle position on each ternary axis. Entries are U / M. The table reports exact sums, minimized separately. All choices must work from every starting point.

| Ternary axes | Joint | Power | Independent functions | Product profiles | New vs six | Point minimum by number of centers |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 1,048 / 1,776 | 1,048 / 1,776 | 1,048 / 1,776 | 256 | 160 | 32, 26, 24 |
| 3 | 1,514 / 3,368 | 1,518 / 3,392 | 1,518 / 3,392 | 1187 | 834 | 32, 26, 24, 23 |
| 4 | 2,213 / 6,544 | 2,277 / 6,784 | 2,277 / 6,784 | 3299 | 2400 | 32, 26, 24, 23, 23 |

## Coverage of the product comparison

The center column gives the size of the group center. Orders count elements of orders 1, 2, 4, 8 and 16. Each remaining column gives the best independent-function score and the final one the best cost at the all-middle starting point.

| Group | Center | Orders | Two | Three | Four | All middle |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 16 | 1, 1, 2, 4, 8 | 1,052 / 1,784 | 1,526 / 3,416 | 2,289 / 6,832 | 23 |
| 1 | 16 | 1, 3, 4, 8, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 2 | 16 | 1, 3, 12, 0, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 3 | 16 | 1, 7, 8, 0, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 4 | 16 | 1, 15, 0, 0, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 5 | 4 | 1, 3, 12, 0, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 6 | 4 | 1, 11, 4, 0, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 7 | 4 | 1, 7, 8, 0, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 8 | 4 | 1, 3, 12, 0, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 9 | 4 | 1, 7, 8, 0, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 10 | 4 | 1, 3, 4, 8, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 11 | 2 | 1, 9, 2, 4, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 12 | 2 | 1, 5, 6, 4, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |
| 13 | 2 | 1, 1, 10, 4, 0 | 1,048 / 1,776 | 1,518 / 3,392 | 2,277 / 6,784 | 23 |

## Exact mean number of physical changes across the sixteen shifts

Each fixed product is optimized per state and shape. Free choice allows a different product per starting address at no cost. Both include the commands for each header and local inverse. A positive difference means the joint code uses fewer changes.

| State | Profiles | Joint | Fixed product | Free choice | Difference vs fixed | Difference vs free |
| --- | --- | --- | --- | --- | --- | --- |
| A | 39, 640, 1553 | 225,496,378.75 | 226,046,848.4375 | 223,478,098.8125 | 550,469.6875 | -2,018,279.9375 |
| B | 39, 356, 1783 | 244,059,055.4375 | 246,236,541.625 | 238,579,734.375 | 2,177,486.1875 | -5,479,321.0625 |
| AB | 39, 356, 1783 | 244,136,871.5625 | 246,317,381.5625 | 238,653,929.9375 | 2,180,510 | -5,482,941.625 |
| C | 14, 233, 2696 | 254,629,452.3125 | 257,374,475.4375 | 247,415,761.5 | 2,745,023.125 | -7,213,690.8125 |
| AC | 37, 233, 1740 | 254,619,384 | 257,420,171.3125 | 247,375,870.4375 | 2,800,787.3125 | -7,243,513.5625 |
| BC | 39, 6, 1393 | 254,363,775.8125 | 257,335,855.1875 | 247,038,462 | 2,972,079.375 | -7,325,313.8125 |
| ABC | 39, 640, 1740 | 254,445,289.875 | 257,419,707.5 | 247,117,060.4375 | 2,974,417.625 | -7,328,229.4375 |
| D | 39, 6, 1491 | 245,433,394.8125 | 247,736,646.5 | 239,708,686.4375 | 2,303,251.6875 | -5,724,708.375 |
| AD | 2, 233, 380 | 245,504,247.4375 | 247,807,690.375 | 239,777,234.1875 | 2,303,442.9375 | -5,727,013.25 |
| BD | 2, 400, 1740 | 245,564,834.3125 | 247,870,780.3125 | 239,835,424.3125 | 2,305,946 | -5,729,410 |
| ABD | 37, 233, 1740 | 245,626,517.125 | 247,932,309.3125 | 239,896,053.1875 | 2,305,792.1875 | -5,730,463.9375 |
| CD | 158, 233, 2118 | 255,744,516.4375 | 258,836,762.0625 | 248,175,947.5 | 3,092,245.625 | -7,568,568.9375 |
| ACD | 161, 356, 380 | 255,819,172.125 | 258,911,132.25 | 248,247,997.75 | 3,091,960.125 | -7,571,174.375 |
| BCD | 158, 6, 102 | 255,882,606.625 | 258,976,282 | 248,308,599.4375 | 3,093,675.375 | -7,574,007.1875 |
| ABCD | 156, 6, 1740 | 255,944,188.5 | 259,038,869.0625 | 248,367,756.875 | 3,094,680.5625 | -7,576,431.625 |
