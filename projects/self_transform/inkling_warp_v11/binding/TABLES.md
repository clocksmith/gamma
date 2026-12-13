# Decisions on development narratives

Cells give **correct decisions / correctly ordered pairs / complete pairs**. The denominators per task are 32 / 16 / 16. YES requires a strictly positive margin.

| Method | Disagreement | Exactly two | Permission | Amendments | All 128 / 64 / 64 |
|---|---:|---:|---:|---:|---:|
| FP16 sites | 17 / 9 / 1 | 16 / 7 / 1 | 22 / 14 / 6 | 16 / 6 / 0 | 71 / 36 / 8 |
| Q16 sites | 17 / 9 / 1 | 16 / 7 / 1 | 22 / 14 / 6 | 16 / 6 / 0 | 71 / 36 / 8 |
| Q16 + fit offset | 15 / 9 / 5 | 14 / 7 / 3 | 28 / 14 / 12 | 17 / 6 / 4 | 74 / 36 / 24 |
| Four examples | 16 / 8 / 7 | 16 / 8 / 5 | 30 / 16 / 14 | 12 / 4 / 3 | 74 / 36 / 29 |
| Eight examples | 21 / 9 / 8 | 17 / 9 / 1 | 31 / 16 / 15 | 15 / 8 / 4 | 84 / 42 / 28 |
| Text ridge | 18 / 8 / 4 | 16 / 4 / 0 | 14 / 4 / 2 | 16 / 4 / 1 | 64 / 20 / 7 |
| Paired text ridge | 18 / 7 / 4 | 16 / 4 / 0 | 14 / 4 / 2 | 16 / 4 / 0 | 64 / 19 / 6 |
| Role tags + text ridge | 27 / 13 / 13 | 20 / 9 / 8 | 21 / 10 / 9 | 13 / 6 / 6 | 81 / 38 / 36 |
| Role tags + paired text ridge | 27 / 13 / 13 | 20 / 10 / 8 | 21 / 10 / 9 | 13 / 6 / 6 | 81 / 39 / 36 |

## Enrollment

The threshold columns bound complete pairs, separately for a score that increases with the original margin and one that decreases. Only the increasing bound is in the frozen gate. The demonstration column gives the higher complete count of four and eight examples. The offset is learned using 48 Q16 fitting scores per task and their known class balance.

| Task | FP16 increasing / decreasing | Q16 increasing / decreasing | Best demonstrations | Offset | Pass |
|---|---:|---:|---:|---:|---|
| Disagreement | 8 / 6 | 8 / 6 | 8 | -0.9383 | yes |
| Exactly two | 5 / 6 | 5 / 6 | 5 | -2.4208 | yes |
| Permission | 13 / 1 | 13 / 1 | 15 | +1.6217 | no |
| Amendments | 6 / 7 | 6 / 7 | 4 | -3.1779 | yes |

Panel retired before training. The independent test is closed.

* S3 failed fp16_increasing_ceiling_le_9, fp16_ordered_le_10, max_icl_complete_le_10, q16_increasing_ceiling_le_9, q16_ordered_le_10

## Change from Q16

| Method | Pairs reordered correctly | Pairs reordered incorrectly | Corrected answers | Broken answers |
|---|---:|---:|---:|---:|
| FP16 sites | 0 | 0 | 0 | 0 |
| Q16 + fit offset | 0 | 0 | 24 | 21 |
| Four examples | 12 | 12 | 27 | 24 |
| Eight examples | 14 | 8 | 22 | 9 |
| Text ridge | 9 | 25 | 45 | 52 |
| Paired text ridge | 8 | 25 | 47 | 54 |
| Role tags + text ridge | 16 | 14 | 39 | 29 |
| Role tags + paired text ridge | 17 | 14 | 39 | 29 |

## Measurement cost

| CPU path | Decisions | Logical tokens | Packed nodes | Seconds |
|---|---:|---:|---:|---:|
| fp16_val | 128 | 13,558 | 2,854 | 145.05 |
| q16_fit | 192 | 20,364 | 4,451 | 209.23 |
| q16_val | 128 | 13,558 | 2,854 | 129.24 |
| icl4_val | 128 | 30,838 | 4,027 | 188.19 |
| icl8_val | 128 | 47,350 | 5,270 | 247.96 |

Peak reported RSS including mapped files was 20.11 GiB. Time covers a single CPU pass per condition in a fixed order, including its prefix packing and scoring, excluding model load. It does not measure a resident GPU, warm cache speed or live serving.
