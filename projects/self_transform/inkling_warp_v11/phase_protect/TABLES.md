# Guaranteed independent bits per position

Each entry charges all 604 physical slots. Each profile uses 512 new blocks. A trit is a choice among three phases. Selection used the *other* 512 blocks in total, prior to assessing these 2,048 blocks.

| Construction | Seed | Total fit bits | Lowest across seeds | Highest across seeds |
|---|---:|---:|---:|---:|
| graph | 11 | 422,926 | 422,237 | 422,926 |
| two | 22 | 419,062 | 416,326 | 419,062 |
| three | 23 | 420,099 | 419,597 | 420,099 |

| Endpoint probability | Graph | Systematic 2 | Systematic 3 | Better systematic per block¹ | Parity | Paired endpoints¹ | Physical ceiling¹ |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0/1 | 1.57119 | 1.57119 | 1.57119 | 1.57119 | 1.00000 | 1.58496 | 1.58496 |
| 1/7 | 1.41823 | 1.41358 | 1.40957 | 1.41892 | 1.00000 | 1.47211 | 1.50166 |
| 2/7 | 1.29327 | 1.27859 | 1.28096 | 1.29096 | 1.00000 | 1.35824 | 1.41761 |
| 2/5 | 1.18115 | 1.15108 | 1.16580 | 1.17359 | 1.00000 | 1.26756 | 1.35068 |

¹ The first marked column chooses a systematic code using cost-free hindsight. The last two convey the affected locations to the decoder for free and aggregate fractional bits. All three are favorable allowances. Parity has no tag.

| Endpoint probability | Relative | Shared default | Two free shifts | Quarter turns |
|---|---:|---:|---:|---:|
| 0/1 | 1.38684 (16) | 1.38684 (16) | 1.28779 (16) | 1.12500 (8) |
| 1/7 | 1.24146 (13) | 1.24146 (13) | 1.25781 (16) | 1.11809 (16) |
| 2/7 | 1.09159 (9) | 1.09164 (9) | 1.13242 (13) | 1.09180 (32) |
| 2/5 | 1.00687 (7) | 1.00733 (7) | 1.04724 (11) | 1.07255 (32) |

For the smaller blocks, parentheses are the best group lengths per profile including one flag slot. We round the aggregate *up* to favor these alternatives. The allowance for shared default assumes one common phase remains available.

| Endpoint probability | Endpoint count | Graph bits | Parity fallback |
|---|---:|---:|---:|
| 0/1 | 0 | 485,888 | 0/512 blocks |
| 1/7 | 44,037 | 438,584 | 0/512 blocks |
| 2/7 | 88,475 | 399,941 | 0/512 blocks |
| 2/5 | 123,858 | 365,269 | 0/512 blocks |

Calibration took 2.31 s at 49,627,136 bytes process high water. Physical capacity screen allowed by the rate test. No model weights, answer quality or actual installation enter this result.
