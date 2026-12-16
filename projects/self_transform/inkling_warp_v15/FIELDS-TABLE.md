# What the examples cover

| Desk | Cases | Domain vocabulary | Fields seen with action | Ordered fields seen in domain | Global vocabulary |
|---|---:|---:|---:|---:|---:|
| agenda | 24 | 24 | 21 | 21 | 24 |
| inbox | 20 | 18 | 15 | 15 | 19 |
| media | 20 | 18 | 17 | 12 | 20 |
| travel | 20 | 16 | 13 | 8 | 18 |
| local | 20 | 20 | 17 | 9 | 20 |
| general | 24 | 21 | 20 | 20 | 24 |
| all | 128 | 117 | 103 | 85 | 125 |

## Outside predictors

| Fit | Method | Action | Plain | Transition | Both | Action prior | Dual coefficient bytes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 192 | text | 92 | 28 | 22 | 37 | 36 | 853,312 |
| 192 | boundary | 106 | 25 | 39 | 34 | 7 | 853,312 |
| 192 | neighbors | 107 | 43 | 39 | 43 | 29 | 853,312 |
| 192 | joint | 104 | 44 | 27 | 43 | 48 | 853,312 |
| 256 | text | 99 | 29 | 25 | 42 | 40 | 1,138,496 |
| 256 | boundary | 111 | 28 | 42 | 36 | 6 | 1,138,496 |
| 256 | neighbors | 112 | 48 | 45 | 48 | 30 | 1,138,496 |
| 256 | joint | 109 | 46 | 32 | 46 | 48 | 1,138,496 |

Best complete result 48/128 from joint with 192 examples and rule 3 (zero based).

| Desk | Action | Fields | Complete | Complete with all field names visible in catalog |
|---|---:|---:|---:|---:|
| agenda | 16 | 11 | 8 | 8/24 |
| inbox | 18 | 9 | 7 | 7/18 |
| media | 16 | 5 | 5 | 5/18 |
| travel | 17 | 11 | 9 | 8/16 |
| local | 14 | 4 | 4 | 4/20 |
| general | 23 | 16 | 15 | 13/21 |
| all | 104 | 56 | 48 | 45/117 |

The predictors can use names from other domains. The feature store and text index are additional state beyond the dual coefficients. This is an optimistic comparison across 32 settings.
