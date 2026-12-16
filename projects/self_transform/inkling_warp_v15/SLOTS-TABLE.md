# Remapping outer expert addresses

| Rule | Fresh GB | Timed GB | Four examples GB |
|---|---:|---:|---:|
| actual | 413.533 | 408.674 | 1088.431 |
| lru | 353.927 | 352.976 | 1042.845 |
| freq | 331.683 | 330.070 | 1017.378 |
| prior | 302.878 | 300.746 | 971.778 |
| even-lru | 356.607 | 355.740 | 1045.143 |
| even-freq | 334.535 | 333.011 | 1021.792 |
| even-density | 343.421 | 341.712 | 1036.188 |
| even-decay | 332.047 | 330.461 | 1019.078 |
| even-soon | 353.121 | 351.366 | 1048.970 |
| even-clock | 334.482 | 333.237 | 1026.045 |
| wide-lru | 371.636 | 370.355 | 1059.111 |
| wide-freq | 345.194 | 343.888 | 1031.416 |
| wide-density | 352.027 | 350.876 | 1045.086 |
| wide-decay | 341.989 | 340.462 | 1028.664 |
| wide-soon | 363.245 | 362.694 | 1053.938 |
| wide-clock | 345.208 | 345.547 | 1033.073 |
| future | 256.055 | 255.870 | 907.170 |

Decimal GB. A layout name includes uploading the new indices. The four flexible rules without a layout get free addressing. Future sees the whole request.

| Arm | Best control | Upload saving, wide-clock | Best implemented-layout control | Gap to that control |
|---|---|---:|---|---:|
| fresh | prior | -13.98% | even-decay | -3.96% |
| timed | prior | -14.90% | even-decay | -4.57% |
| shots | prior | -6.31% | even-decay | -1.37% |

Each request starts empty. All traffic except actual is reconstructed offline. The check simulates row identities in all four device buffers, without measuring elapsed GPU time.
