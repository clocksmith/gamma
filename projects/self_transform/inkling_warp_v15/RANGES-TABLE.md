# Joint selection of an action and typed spans

## Independent

2,413,290 bytes. 76 objective evaluations. Mean fitting loss 21.1063 to 0.2341.

| Domain | Cases | Actions | Values | Fields | Exact | Won vs retrieval | Lost | New complete fields | Restored missing values |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| agenda | 24 | 20 | 13 | 12 | 10 | 5 | 2 | 0 | 0 |
| inbox | 20 | 18 | 14 | 10 | 8 | 1 | 5 | 0 | 0 |
| media | 20 | 14 | 10 | 4 | 4 | 1 | 4 | 0 | 0 |
| travel | 20 | 19 | 11 | 7 | 6 | 1 | 2 | 0 | 0 |
| local | 20 | 17 | 8 | 6 | 6 | 1 | 6 | 0 | 0 |
| general | 24 | 21 | 23 | 20 | 17 | 5 | 3 | 0 | 1 |
| all | 128 | 109 | 79 | 59 | 51 | 14 | 22 | 0 | 1 |

## Linked

2,413,290 bytes. 74 objective evaluations. Mean fitting loss 21.1063 to 0.1821.

| Domain | Cases | Actions | Values | Fields | Exact | Won vs retrieval | Lost | New complete fields | Restored missing values |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| agenda | 24 | 17 | 14 | 12 | 10 | 4 | 1 | 0 | 0 |
| inbox | 20 | 17 | 14 | 13 | 11 | 1 | 2 | 0 | 0 |
| media | 20 | 14 | 9 | 7 | 7 | 2 | 2 | 0 | 0 |
| travel | 20 | 17 | 13 | 9 | 8 | 3 | 2 | 0 | 0 |
| local | 20 | 16 | 8 | 6 | 6 | 1 | 6 | 0 | 0 |
| general | 24 | 21 | 21 | 19 | 18 | 4 | 1 | 0 | 0 |
| all | 128 | 102 | 79 | 66 | 60 | 15 | 14 | 0 | 0 |

Linking fixed 11 and lost 2 relative to independent scoring.
Consider compression.
The linked model falls below 72 complete requests.
