# Generated training and independently drawn interval coordinates

The cost for comparison uses the observed movement proportion times all 644,087,808 weights, rounded up. It adds 4,341,120 changes to pay for every header bit separately. This is a deliberately high charge, taking no credit for the exclusion of the headers from the body. Every arm trained on the same 128 legs and has two new diagnostic sets of 2,048 legs apiece. Each leg carries 128 bits in 142 adjacent offsets. Numbers below are projections of the generated proportion, with **no input from any new Inkling measurement**.

| States | Code | Training moves | Best of 96, zero based | Center | Broad | Worst vs binary bound | Projected kernel s |
|---:|---|---:|---:|---:|---:|---:|---:|
| 16 | binary | 6,449 | 62 | 234,228,837 | 234,961,923 | +19.351% | 357.8 |
| 16 | multilevel | 4,715 | 78 | 167,438,303 | 177,468,954 | -9.853% | 574.3 |
| 16 | carry | 4,720 | 78 | 168,922,193 | 178,822,172 | -9.165% | 753.1 |
| 16 | phase | 4,713 | 75 | 168,547,898 | 177,433,518 | -9.871% | 568.4 |
| 16 | coupled | 4,778 | 89 | 170,990,779 | 179,936,197 | -8.600% | 650.1 |
| 64 | binary | 6,451 | 89 | 234,452,528 | 234,629,709 | +19.183% | 564.6 |
| 64 | multilevel | 4,477 | 83 | 160,100,801 | 169,230,044 | -14.038% | 1336.5 |
| 64 | carry | 4,464 | 37 | 159,617,984 | 169,537,896 | -13.881% | 1618.5 |
| 64 | phase | 4,434 | 93 | 158,302,416 | 167,653,135 | -14.839% | 1321.2 |
| 64 | coupled | 4,506 | 80 | 161,152,813 | 170,135,882 | -13.578% | 1441.0 |

The last column scales one encoding and decoding pass using the slower of two median generated sample times to all 15 states. It omits acquisition, factor expansion, reconstruction, repeated preflight, matrix operations and scoring. It does not estimate serving speed. Runtime projection in the gate sums all five methods at the selected width.

The first qualifying width has 16 states and selects **phase**. The estimated full kernel pass for five methods is 2903.8 s.
