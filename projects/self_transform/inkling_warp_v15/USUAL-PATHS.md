# Which actions can still lead to a correct call?

125/128 reference paths accepted. Maximum 31 tokens including termination, limit 48.
The known role dictionary limits the available paths. Reaching 90 percent needs at least 116 correct calls.

| Method | Exact | Impossible label | Other action errors | Feasible with action fixed | Required field fixes | Spare allowed errors |
|---|---:|---:|---:|---:|---:|---:|
| catalog | 36 | 3 | 31 | 94 | Needs better actions | -22 |
| atlas | 60 | 3 | 11 | 114 | Needs better actions | -2 |
| near | 68 | 3 | 10 | 115 | Needs better actions | -1 |
| shared | 63 | 3 | 11 | 114 | Needs better actions | -2 |

Missing names take precedence over action errors. A negative spare count is a shortfall even with perfect fields on the remaining actions.
