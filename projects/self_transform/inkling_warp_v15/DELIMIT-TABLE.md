# Separating positions from labels on the open 128 calls

| Reader | Array B | Action | Values | Fields | Exact | Versus | Won | Lost | With retrieval action |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| early | 2996164 | 107 | 83 | 69 | 62 | 6 | 7 | 6 | 64 |
| late | 2996164 | 109 | 88 | 69 | 61 | 48 | 13 | 12 | 64 |
| split | 5992328 | 109 | 83 | 68 | 62 | 6 | 8 | 7 | 63 |

Strongest fixed pair among 77 sources has 67 exact calls, using near actions and block6-linked fields. Per-request oracle 107.
An action is available on 127, an ordered field list on 108. Missing only the fields on 20 and only the action on 1.

## Four fitting folds of 64 calls

| Family | First three | Prior 6 | Prior 48 | Selection fold | Chosen settings |
|---|---:|---:|---:|---:|---|
| early | 73 | 65 | 80 | 35 | 0.5, -1.0, 0.0 |
| late | 79 | 65 | 80 | 32 | 0.5, 0.0, 0.0 |
| split | 79 | 65 | 80 | 34 | 0.5, -1.0, 0.0 |
