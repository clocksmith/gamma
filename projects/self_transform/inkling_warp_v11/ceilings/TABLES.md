# Where did the missing pairs go?

Each task has 16 opposite-label development pairs. All columns count pairs. The four middle loss columns between Written and Ordered sum to 16 minus Written.

| Policy | Written | Same answers | Cycle loss | Cutoff loss | Rule gap | Ordered | Complete | Confidence order | Confidence ceiling |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Disagreement | 8 | 4 | 3 | 1 | 0 | 9 | 8 | 13 | 11 |
| Exactly two | 9 | 4 | 0 | 2 | 1 | 12 | 10 | 15 | 13 |
| Permission | 9 | 5 | 1 | 0 | 1 | 10 | 10 | 13 | 10 |
| Amendments | 1 | 12 | 1 | 0 | 2 | 3 | 3 | 8 | 5 |
| Total | 27 | 25 | 5 | 3 | 4 | 34 | 31 | 49 | 39 |

Written uses the prescribed rule on yes/no answers. Ordered and Complete maximize the two objectives independently over arbitrary functions of those same answers. The last columns keep the original factual margins and compare the best YES and NO assignments. Only the order uses no validation labels for selection. The confidence ceiling gives each policy its own hindsight threshold.
