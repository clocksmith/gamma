# What accounted for the largest gradients?

These are 256 fitting requests and 3,611 target tokens at frozen weights. The [development scores](../slot_calls/RANKS.md) measure complete generations separately.

At the base, pure delimiters and stop contributed 11.6% of the signed projection onto the leading four directions per site. They contributed more than half at 0 of three sites. The [predeclared majority test](PLAN.md) failed.

The leading four directions captured 91.2% of total squared gradient norm before fitting and 81.7% after rank four. The drop reached 15 percentage points at 1 of three sites. The joint flattening test failed.

Signed contributions sum to one and can be negative. Each layer is truncated independently. Joint contributions use sums across layers before division. All visits of a shared layer contribute to its gradient.

| Weights | Correct tokens | Mean loss | Syntax contribution | Content contribution | Top 4 energy |
|---|---:|---:|---:|---:|---:|
| base | 1795 | 3.11172 | 0.11627 | 0.88373 | 0.91162 |
| r4 | 3355 | 0.23928 | -0.00995 | 1.00995 | 0.81727 |
| r32 | 3407 | 0.17460 | 0.30849 | 0.69151 | 0.84053 |

## Fit accuracy and mean token loss

| Role | Base | Rank 4 | Rank 32 |
|---|---:|---:|---:|
| action | 132/896, 7.0407 | 829/896, 0.2519 | 856/896, 0.1559 |
| field | 320/938, 3.4426 | 818/938, 0.4552 | 845/938, 0.3438 |
| value | 600/765, 0.7872 | 727/765, 0.1398 | 736/765, 0.1027 |
| delimiter | 679/756, 0.2867 | 739/756, 0.0844 | 729/756, 0.0795 |
| mixed | No tokens | No tokens | No tokens |
| stop | 64/256, 3.4364 | 242/256, 0.1587 | 241/256, 0.1155 |

Tokens that span multiple roles count as content. A correct token uses the supplied preceding tokens.

## Projection of syntax and content onto the leading four directions

| Weights | Layer | Syntax | Content | Cosine between gradients |
|---|---:|---:|---:|---:|
| base | 11 | 0.12893 | 0.87107 | 0.14040 |
| base | 17 | 0.09674 | 0.90326 | 0.07511 |
| base | 23 | 0.12561 | 0.87439 | -0.06720 |
| r4 | 11 | 0.03907 | 0.96093 | -0.35643 |
| r4 | 17 | -0.03903 | 1.03903 | -0.56637 |
| r4 | 23 | -0.02311 | 1.02311 | -0.60703 |
| r32 | 11 | 0.21309 | 0.78691 | -0.24255 |
| r32 | 17 | 0.37330 | 0.62670 | -0.35498 |
| r32 | 23 | 0.31128 | 0.68872 | -0.34718 |

## Squared singular values and norms

The participation ratio is the reciprocal sum of squared energy fractions over the entire spectrum.

| Weights | Layer | Gradient | Norm | Top 4 energy | Top 32 energy | Participation ratio |
|---|---:|---:|---:|---:|---:|---:|
| base | 11 | whole | 10.0214 | 0.89135 | 0.99040 | 1.663 |
| base | 11 | syntax | 3.04983 | 0.91470 | 0.98930 | 1.685 |
| base | 11 | content | 9.12747 | 0.89315 | 0.99043 | 1.633 |
| base | 17 | whole | 8.9677 | 0.90653 | 0.99087 | 2.000 |
| base | 17 | syntax | 2.55363 | 0.90548 | 0.99002 | 2.004 |
| base | 17 | content | 8.40677 | 0.91131 | 0.99165 | 1.966 |
| base | 23 | whole | 5.59736 | 0.98963 | 0.99903 | 1.230 |
| base | 23 | syntax | 2.16526 | 0.99924 | 0.99996 | 1.023 |
| base | 23 | content | 5.30915 | 0.99113 | 0.99907 | 1.177 |
| r4 | 11 | whole | 0.286904 | 0.75888 | 0.91835 | 2.762 |
| r4 | 11 | syntax | 0.141543 | 0.82209 | 0.95625 | 2.293 |
| r4 | 11 | content | 0.305057 | 0.79374 | 0.93342 | 2.477 |
| r4 | 17 | whole | 0.29393 | 0.75300 | 0.91729 | 3.037 |
| r4 | 17 | syntax | 0.197681 | 0.86655 | 0.97755 | 2.161 |
| r4 | 17 | content | 0.356608 | 0.81048 | 0.94631 | 2.561 |
| r4 | 23 | whole | 0.309965 | 0.92508 | 0.98654 | 1.470 |
| r4 | 23 | syntax | 0.232346 | 0.99689 | 0.99992 | 1.109 |
| r4 | 23 | content | 0.390012 | 0.94734 | 0.99263 | 1.406 |
| r32 | 11 | whole | 0.213851 | 0.72035 | 0.90298 | 3.165 |
| r32 | 11 | syntax | 0.126923 | 0.81960 | 0.95369 | 2.438 |
| r32 | 11 | content | 0.205629 | 0.75349 | 0.91461 | 2.742 |
| r32 | 17 | whole | 0.243769 | 0.74425 | 0.91776 | 3.276 |
| r32 | 17 | syntax | 0.189361 | 0.86545 | 0.97872 | 2.018 |
| r32 | 17 | content | 0.234804 | 0.75987 | 0.92742 | 3.165 |
| r32 | 23 | whole | 0.323397 | 0.94778 | 0.99161 | 1.325 |
| r32 | 23 | syntax | 0.241333 | 0.99706 | 0.99992 | 1.087 |
| r32 | 23 | content | 0.314793 | 0.94729 | 0.99246 | 1.333 |

Run `bash verify.sh` here to reproduce the tables and both decisions from the archived measurements. A broad spectrum alone cannot establish a behavioral advantage for a weight edit.
