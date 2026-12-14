# How much room remains at one bit per coordinate?

The library of 71,500,900 bytes contains all four sets of factors in every row. Letters A through D denote published releases 1, 2, 6 and 9. The extra space in each state pays for 542,640 bytes of headers and the exact index of each starting strip. The actual number of available bytes uses whole bytes and the fixed pairing rules.

Equal fails counts the strips unable to hold their share under allocation by weight count. Remaining counts all usable bytes after subtracting all charges. Proportional means allocating the library in proportion to each strip’s remaining space after the local index and header.

| Active | Usable | Origin bytes | Library + index + headers | Remaining | Equal fails | Proportional |
| --- | --- | --- | --- | --- | --- | --- |
| A | 80,408,189 | 47,727 | 72,091,267 | 8,316,922 | 0 | Pass |
| B | 80,430,367 | 106,625 | 72,150,165 | 8,280,202 | 0 | Pass |
| AB | 80,430,389 | 131,125 | 72,174,665 | 8,255,724 | 0 | Pass |
| C | 80,443,608 | 62,283 | 72,105,823 | 8,337,785 | 0 | Pass |
| AC | 80,443,629 | 94,611 | 72,138,151 | 8,305,478 | 0 | Pass |
| BC | 80,443,659 | 127,386 | 72,170,926 | 8,272,733 | 0 | Pass |
| ABC | 80,443,610 | 151,066 | 72,194,606 | 8,249,004 | 0 | Pass |
| D | 80,431,846 | 149,635 | 72,193,175 | 8,238,671 | 0 | Pass |
| AD | 80,431,910 | 170,794 | 72,214,334 | 8,217,576 | 0 | Pass |
| BD | 80,431,964 | 189,496 | 72,233,036 | 8,198,928 | 0 | Pass |
| ABD | 80,431,843 | 207,599 | 72,251,139 | 8,180,704 | 0 | Pass |
| CD | 80,445,206 | 169,576 | 72,213,116 | 8,232,090 | 0 | Pass |
| ACD | 80,445,240 | 190,174 | 72,233,714 | 8,211,526 | 0 | Pass |
| BCD | 80,445,247 | 208,499 | 72,252,039 | 8,193,208 | 0 | Pass |
| ABCD | 80,445,277 | 226,365 | 72,269,905 | 8,175,372 | 0 | Pass |

## Movements from ordinary binary16

Exact mean number of changed words over all sixteen shifts of the commanded digits. Positive savings favor the fixed joint table. Per-shape choice lets the group method optimize its decoder by active state and number of ternary axes. Per-point choice gives the group method a separate decoder at each physical start for free. The latter is a bound. Neither computation requires a statistical independence assumption about the messages.

| Active | Parity | Per shape | Per point | Joint | Saved vs shape | Saved vs point |
| --- | --- | --- | --- | --- | --- | --- |
| A | 288,365,068 | 226,147,324.0625 | 223,478,098.8125 | 225,496,378.75 | 650,945.3125 | -2,018,279.9375 |
| B | 288,600,660 | 246,276,460.25 | 238,579,734.375 | 244,059,055.4375 | 2,217,404.8125 | -5,479,321.0625 |
| AB | 288,698,660 | 246,357,224.3125 | 238,653,929.9375 | 244,136,871.5625 | 2,220,352.75 | -5,482,941.625 |
| C | 288,423,292 | 257,422,850.5 | 247,415,761.5 | 254,629,452.3125 | 2,793,398.1875 | -7,213,690.8125 |
| AC | 288,552,604 | 257,462,987.875 | 247,375,870.4375 | 254,619,384 | 2,843,603.875 | -7,243,513.5625 |
| BC | 288,683,704 | 257,355,452.375 | 247,038,462 | 254,363,775.8125 | 2,991,676.5625 | -7,325,313.8125 |
| ABC | 288,778,424 | 257,439,167.1875 | 247,117,060.4375 | 254,445,289.875 | 2,993,877.3125 | -7,328,229.4375 |
| D | 288,772,700 | 247,771,046.75 | 239,708,686.4375 | 245,433,394.8125 | 2,337,651.9375 | -5,724,708.375 |
| AD | 288,857,336 | 247,842,246.125 | 239,777,234.1875 | 245,504,247.4375 | 2,337,998.6875 | -5,727,013.25 |
| BD | 288,932,144 | 247,904,485.5625 | 239,835,424.3125 | 245,564,834.3125 | 2,339,651.25 | -5,729,410 |
| ABD | 289,004,556 | 247,966,018.75 | 239,896,053.1875 | 245,626,517.125 | 2,339,501.625 | -5,730,463.9375 |
| CD | 288,852,464 | 258,851,719.6875 | 248,175,947.5 | 255,744,516.4375 | 3,107,203.25 | -7,568,568.9375 |
| ACD | 288,934,856 | 258,926,124.125 | 248,247,997.75 | 255,819,172.125 | 3,106,952 | -7,571,174.375 |
| BCD | 289,008,156 | 258,990,848.6875 | 248,308,599.4375 | 255,882,606.625 | 3,108,242.0625 | -7,574,007.1875 |
| ABCD | 289,079,620 | 259,053,242.375 | 248,367,756.875 | 255,944,188.5 | 3,109,053.875 | -7,576,431.625 |

* **Yes** — Every proportional allocation fits

* **Yes** — Every equal allocation fits

* **No** — At least one million fewer changes in every state against the single-table choice

* **No** — At least one million fewer changes in every state against the per-point choice

### Computation

One low-priority CPU worker on darwin with NumPy 2.2.3 and PyTorch 2.9.1. Source acquisition and conversion took 1256.51 s, obtaining all factor bytes and rebuilding the four programs took 71.54 s, the entire audit took 1700.50 s and peak RSS was 2,288,189,440 bytes. These are offline costs. No installation, generation or latency measurement occurred.
