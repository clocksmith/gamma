# Using the language model vocabulary as a dictionary

| Basis | Actions | Fields | Complete | agenda | inbox | media | travel | local | general |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| native | 96 | 46 | 40 | 5 | 10 | 5 | 4 | 5 | 11 |
| shuffled | 97 | 49 | 43 | 6 | 9 | 5 | 7 | 3 | 13 |
| generated | 100 | 50 | 47 | 7 | 11 | 5 | 6 | 5 | 13 |

| Native vs | Fixed | Broke | Net |
|---|---:|---:|---:|
| shuffled | 8 | 11 | -3 |
| generated | 5 | 12 | -7 |
| signed | 4 | 21 | -17 |
| full | 5 | 25 | -20 |
| retrieval | 8 | 27 | -19 |

| Desk | Packet B | Expanded maps B |
|---|---:|---:|
| agenda | 14,167 | 663,552 |
| inbox | 11,430 | 506,880 |
| media | 16,256 | 783,360 |
| travel | 13,855 | 645,120 |
| local | 13,853 | 645,120 |
| general | 13,381 | 617,472 |

| Basis | Fit field error % | Fit action error % | Compilation s |
|---|---:|---:|---:|
| native | 13.361 | 15.722 | 5.35 |
| shuffled | 8.123 | 7.916 | 5.25 |
| generated | 7.540 | 7.344 | 5.21 |

Close native vocabulary matching under this rule.
