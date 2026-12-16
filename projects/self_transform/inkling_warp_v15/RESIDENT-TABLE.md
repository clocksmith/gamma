# Reallocating expert memory across physical layers

Each mask plus attention costs 12,784 B. Expert data would occupy 7,835,222,016 B. Calibration 1,676 positions through 48 visits, 74.37 s.

| Method | First six | Recurrent twelve | Last six | Fit selections covered % |
|---|---|---|---|---:|
| uniform | 64 64 64 64 64 64 | 64 64 64 64 64 64 64 64 64 64 64 64 | 64 64 64 64 64 64 | 91.297 |
| visits | 59 62 77 78 71 69 | 90 82 70 83 82 71 96 79 83 80 96 84 | 36 52 35 32 32 37 | 93.565 |
| energy | 70 66 70 76 76 76 | 91 81 67 72 77 74 93 78 80 79 90 76 | 41 56 36 30 36 40 | 91.800 |
| cover | 69 67 73 78 72 77 | 87 78 66 71 72 70 90 77 76 79 90 76 | 42 57 37 32 39 46 | 91.380 |

| Arm | Facts /15 | Positions with restriction | Top-eight overlap % | Wall s |
|---|---:|---:|---:|---:|
| wholeuniform | 13 | 317 | 76.306 | 35.10 |
| tailuniform | 15 | 665 | 92.576 | 147.20 |
| wholevisits | 15 | 2011 | 91.463 | 146.50 |
| tailvisits | 15 | 671 | 94.355 | 154.12 |
| wholeenergy | 14 | 317 | 79.450 | 35.64 |
| tailenergy | 15 | 670 | 92.685 | 147.41 |
| wholecover | 14 | 317 | 79.236 | 35.19 |
| tailcover | 15 | 670 | 92.098 | 147.23 |

Only arms passing all protected first-token questions entered generation.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| tailuniform | 16 | 16 | 15 | 0 | 0 | 8 |
| wholevisits | 15 | 15 | 15 | 0 | 1 | 5 |
| tailvisits | 16 | 16 | 15 | 0 | 0 | 2 |
| tailenergy | 16 | 16 | 15 | 0 | 0 | 8 |
| tailcover | 16 | 16 | 15 | 0 | 0 | 10 |

Whole eligible: none.

Tail eligible: uniform, visits, energy, cover.

CPU total 989.22 s. Peak 21,649,720 KiB. Restricted positions count inputs to the model, including factual and trie positions in whole. Tail has full prefill. Only overlap with ordinary choices at the current inputs is counted. No physical timing inference.
