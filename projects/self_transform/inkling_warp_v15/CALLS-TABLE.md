# One shared program for 32 actions

Fields require every name, value and position. Gains and losses use retrieved actions and block-six fields.

| Domain | Cases | Valid | Action | Fields | Complete | Catalog | Retrieval | Combined | Won | Lost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| agenda | 24 | 24 | 19 | 9 | 8 | 2 | 7 | 12 | 3 | 7 |
| inbox | 20 | 20 | 17 | 11 | 10 | 1 | 12 | 16 | 1 | 7 |
| media | 20 | 19 | 19 | 8 | 8 | 3 | 7 | 5 | 5 | 2 |
| travel | 20 | 20 | 19 | 11 | 10 | 3 | 7 | 11 | 3 | 4 |
| local | 20 | 20 | 20 | 9 | 9 | 2 | 11 | 7 | 4 | 2 |
| general | 24 | 24 | 23 | 17 | 16 | 8 | 15 | 16 | 4 | 4 |
| all | 128 | 127 | 117 | 65 | 61 | 19 | 59 | 67 | 20 | 26 |

Token losses 0.31112 at 32 and 0.23264 at 64 updates. Chose step 64.

15/15 factual answers retained. Active logit RMS change 4.94156.

Program uses 12,360 bytes and expands to 48,416 bytes. Fitting and validation took 1484.69 s.

| Method | Input tokens | Prefill nodes | Generated | Prefill s | Decode s | Peak cache B |
|---|---:|---:|---:|---:|---:|---:|
| shared | 16,926 | 3,636 | 1,842 | 158.60 | 204.43 | 653,526,704 |

Wall 2111.81 s including all checks. Peak RSS 31,383,712 KiB.
Misses the global screening threshold.
