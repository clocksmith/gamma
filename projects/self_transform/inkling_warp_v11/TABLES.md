# Decisions on development narratives

Cells give **correct decisions / correctly ordered pairs / complete pairs**. The denominators per task are 32 / 16 / 16. YES requires a strictly positive margin.

| Method | Disagreement | Exactly two | Permission | Amendments | All 128 / 64 / 64 |
|---|---:|---:|---:|---:|---:|
| FP16 sites | 19 / 10 / 5 | 18 / 6 / 3 | 23 / 16 / 7 | 16 / 6 / 0 | 76 / 38 / 15 |
| Q16 sites | 19 / 10 / 5 | 18 / 6 / 3 | 23 / 16 / 7 | 16 / 6 / 0 | 76 / 38 / 15 |
| Q16 + fit offset | 20 / 10 / 5 | 14 / 6 / 1 | 32 / 16 / 16 | 16 / 6 / 3 | 82 / 38 / 25 |
| Four examples | 21 / 16 / 5 | 16 / 10 / 2 | 31 / 16 / 15 | 18 / 8 / 4 | 86 / 50 / 26 |
| Eight examples | 30 / 16 / 14 | 20 / 12 / 5 | 32 / 16 / 16 | 20 / 9 / 4 | 102 / 53 / 39 |
| Text ridge | 15 / 12 / 0 | 14 / 7 / 3 | 21 / 16 / 5 | 19 / 10 / 6 | 69 / 45 / 14 |
| Paired text ridge | 16 / 12 / 1 | 14 / 7 / 3 | 21 / 16 / 5 | 20 / 10 / 6 | 71 / 45 / 15 |

## Enrollment

The threshold columns bound complete pairs, separately for a score that increases with the original margin and one that decreases. Only the increasing bound is in the frozen gate. The demonstration column gives the higher complete count of four and eight examples. The offset is learned using 48 Q16 fitting scores per task and their known class balance.

| Task | FP16 increasing / decreasing | Q16 increasing / decreasing | Best demonstrations | Offset | Pass |
|---|---:|---:|---:|---:|---|
| Disagreement | 7 / 3 | 7 / 3 | 14 | +0.3135 | no |
| Exactly two | 3 / 5 | 3 / 5 | 5 | -1.1121 | yes |
| Permission | 16 / 0 | 16 / 0 | 16 | +3.2994 | no |
| Amendments | 5 / 4 | 5 / 4 | 4 | -2.9913 | yes |

Panel retired before training. The independent test is closed.

* S1 failed max_icl_complete_le_10

* S3 failed fp16_increasing_ceiling_le_9, fp16_ordered_le_10, max_icl_complete_le_10, q16_increasing_ceiling_le_9, q16_ordered_le_10

## Change from Q16

| Method | Pairs reordered correctly | Pairs reordered incorrectly | Corrected answers | Broken answers |
|---|---:|---:|---:|---:|
| FP16 sites | 0 | 0 | 0 | 0 |
| Q16 + fit offset | 0 | 0 | 23 | 17 |
| Four examples | 13 | 1 | 33 | 23 |
| Eight examples | 18 | 3 | 31 | 5 |
| Text ridge | 14 | 7 | 23 | 30 |
| Paired text ridge | 14 | 7 | 26 | 31 |

## Measurement cost

| CPU path | Decisions | Logical tokens | Packed nodes | Seconds |
|---|---:|---:|---:|---:|
| fp16_val | 128 | 11,351 | 2,572 | 119.05 |
| q16_fit | 192 | 17,197 | 4,101 | 184.66 |
| q16_val | 128 | 11,351 | 2,572 | 113.35 |
| icl4_val | 128 | 23,671 | 3,139 | 140.59 |
| icl8_val | 128 | 37,559 | 3,985 | 180.28 |

Peak reported RSS including mapped files was 20.07 GiB. Time covers a single CPU pass per condition in a fixed order, including its prefix packing and scoring, excluding model load. It does not measure a resident GPU, warm cache speed or live serving.
