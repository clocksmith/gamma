## Traffic under different expert placements

| Program | Cold GB | Current GB | LRU GB | Local counts GB | Prior counts GB | Oracle GB | Prior over best local | Oracle over best local |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| fresh | 522.741 | 413.533 | 353.927 | 331.683 | 302.878 | 256.055 | 8.68% | 22.80% |
| timed | 517.035 | 408.674 | 352.976 | 330.070 | 300.746 | 255.870 | 8.88% | 22.48% |
| shots | 1187.757 | 1088.431 | 1042.845 | 1017.378 | 971.778 | 907.170 | 4.48% | 10.83% |

Decimal GB over 16 code requests. Cold and current follow the device event counters. The other columns simulate flexible placement at the same data capacity. Positive means fewer uploaded bytes. The oracle has access to the complete future trace. No timing claim.
