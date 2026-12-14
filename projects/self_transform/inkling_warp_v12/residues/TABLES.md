# Accuracy of the physical update

The same six programs start from the same three resident matrices. Relative errors are percentages of intended movement. An address is a requested word, including the second half of a skipped pair. The first two columns report dropped addresses in the coarse and simple fine encodings. Both complete encodings dropped zero.

| Program | Coarse drops | Fine drops | Coarse % | Fine % | Ordered % | Reverse % | Coarse / reverse | Fine / reverse |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 13,852 | 94 | 2.266884 | 0.176730 | 0.004453 | 0.002516 | 900.9 | 70.2 |
| B | 13,858 | 94 | 2.411115 | 0.185662 | 0.004368 | 0.002350 | 1026.2 | 79.0 |
| C | 13,852 | 94 | 2.439977 | 0.207068 | 0.006526 | 0.003634 | 671.5 | 57.0 |
| Q | 10,444 | 74 | 2.233704 | 0.189010 | 0.020876 | 0.017780 | 125.6 | 10.6 |
| T | 13,852 | 94 | 3.104939 | 0.265163 | 0.009214 | 0.001691 | 1835.8 | 156.8 |
| U | 13,852 | 94 | 3.105964 | 0.264996 | 0.006510 | 0.005355 | 580.0 | 49.5 |

The secondary target rounds Q and U to an integer increment. For the others the primary target is already discrete. Maximum errors are in weight units against the primary target. The worst entry and the norm across all entries need not improve together.

| Program | Ordered max | Reverse max | Reverse grid error % | Changed by reverse | Expanded parameter bytes |
|---|---:|---:|---:|---:|---:|
| A | 1.30818e-05 | 1.31428e-05 | 0.002516 | 14,154,810 | 22,344 |
| B | 1.64355e-05 | 1.30981e-05 | 0.002350 | 14,154,653 | 22,344 |
| C | 1.30818e-05 | 1.30087e-05 | 0.003634 | 14,154,402 | 22,344 |
| Q | 1.31368e-05 | 1.22324e-06 | 0.000420 | 21,233,664 | 80,640 |
| T | 1.30818e-05 | 1.30236e-05 | 0.001691 | 14,070,528 | 22,344 |
| U | 1.31215e-05 | 1.19804e-06 | 0.000138 | 14,105,088 | 793,344 |

84 accepted state changes. Both five-step removals reached the independently installed BC state and both streams returned to the original hash. The numerical gate passed.

A pairs siblings. B crosses groups. C applies three real shears. T uses a fitted shift. Q merges a two-bit rank-one LoRA. U rescales the shift from A. No language outputs enter this comparison.
