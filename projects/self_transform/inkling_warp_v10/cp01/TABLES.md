# CP01 development screen

Each decision column reports items correct out of 32 and complete pairs out of 16. The last column counts Q16 errors on true YES and true NO cases respectively.

| Specialty | FP16 sites | Q16 sites | Fit intercept | Keyword | Q16 errors | Qualified |
|---|---:|---:|---:|---:|---:|---|
| S1 | 18 / 3 | 18 / 3 | 23 / 9 | 16 / 0 | 13 / 1 | no |
| S2 | 25 / 9 | 25 / 9 | 25 / 9 | 16 / 0 | 4 / 3 | no |
| S3 | 24 / 8 | 24 / 8 | 30 / 14 | 16 / 1 | 8 / 0 | no |
| S4 | 25 / 9 | 25 / 9 | 29 / 13 | 20 / 4 | 0 / 7 | no |

Direct template rules answer all 32 per specialty. The keyword comparison is weaker. Accuracy here cannot justify a deployment claim.

| Specialty | FP16 to Q16 flips | Correct Q16 pair ordering | Best possible complete pairs at one threshold | Failed checks |
|---|---:|---:|---:|---|
| S1 | 0 | 13 | 10 | fp16, offset_gain_at_most_5_pp, q16 |
| S2 | 0 | 15 | 11 | fp16, q16 |
| S3 | 0 | 15 | 14 | fp16, offset_gain_at_most_5_pp, q16 |
| S4 | 0 | 16 | 13 | fp16, heuristic_below_60_pct, offset_gain_at_most_5_pp, q16 |

Ordering and the threshold bound are post hoc descriptions of the validation margins. No validation threshold is reused. The reported intercept uses fitting examples only.

CPU screen time, excluding model load and setup, was 348.55 seconds. Peak reported process RSS including mapped pages was 19.29 GiB.
