# Shared sign vectors across word positions

The last row for each method sums its six programs. Local counts FP32 arrays only. Both compact rows include the full packet.

| Fit | Desk | B | Actions | Fields | Exact | Won vs full | Lost | Won vs retrieval | Lost |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| local | agenda | 682,696 | 17 | 12 | 10 | 0 | 0 | 4 | 1 |
| local | inbox | 525,812 | 17 | 13 | 11 | 0 | 0 | 1 | 2 |
| local | media | 802,628 | 14 | 7 | 7 | 0 | 0 | 2 | 2 |
| local | travel | 664,220 | 17 | 9 | 8 | 0 | 0 | 3 | 2 |
| local | local | 664,220 | 16 | 6 | 6 | 0 | 0 | 1 | 6 |
| local | general | 636,556 | 21 | 19 | 18 | 1 | 1 | 4 | 1 |
| local | all | 3,976,132 | 102 | 66 | 60 | 1 | 1 | 15 | 14 |
| weight | agenda | 14,773 | 18 | 8 | 6 | 1 | 5 | 3 | 4 |
| weight | inbox | 12,248 | 16 | 12 | 9 | 1 | 3 | 2 | 5 |
| weight | media | 16,090 | 13 | 4 | 4 | 0 | 3 | 0 | 3 |
| weight | travel | 14,181 | 17 | 4 | 3 | 0 | 5 | 0 | 4 |
| weight | local | 14,179 | 14 | 5 | 4 | 0 | 2 | 1 | 8 |
| weight | general | 14,151 | 21 | 12 | 12 | 1 | 7 | 2 | 5 |
| weight | all | 85,622 | 99 | 45 | 38 | 3 | 25 | 8 | 29 |
| response | agenda | 14,773 | 18 | 10 | 9 | 0 | 1 | 4 | 2 |
| response | inbox | 12,248 | 16 | 12 | 10 | 1 | 2 | 2 | 4 |
| response | media | 16,090 | 13 | 6 | 6 | 1 | 2 | 1 | 2 |
| response | travel | 14,181 | 17 | 8 | 7 | 0 | 1 | 2 | 2 |
| response | local | 14,179 | 17 | 6 | 6 | 0 | 0 | 1 | 6 |
| response | general | 14,151 | 22 | 20 | 19 | 2 | 1 | 4 | 0 |
| response | all | 85,622 | 103 | 62 | 57 | 4 | 7 | 14 | 16 |

Response fitting fixes 20 and loses 1 vs weight fitting.
The largest compact packet is 16,090 bytes.
Stop this representation before live service.
