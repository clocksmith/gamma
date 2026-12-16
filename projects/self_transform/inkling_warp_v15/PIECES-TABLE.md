# What could perfect selection repair?

All choices here use the answers. Each bound requires an available action.

## Three prompts

| Domain | Cases | Action | Whole list | Intact fields | Added | Any names | Added | Missing pairs | Missing values |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| agenda | 24 | 22 | 11 | 16 | 5 | 18 | 2 | 6 | 4 |
| inbox | 20 | 19 | 13 | 13 | 0 | 17 | 4 | 8 | 2 |
| media | 20 | 20 | 9 | 12 | 3 | 15 | 3 | 9 | 6 |
| travel | 20 | 20 | 10 | 13 | 3 | 15 | 2 | 7 | 5 |
| local | 20 | 19 | 12 | 14 | 2 | 16 | 2 | 7 | 5 |
| general | 24 | 22 | 16 | 17 | 1 | 21 | 4 | 6 | 2 |
| all | 128 | 122 | 71 | 85 | 14 | 102 | 17 | 43 | 24 |

Domains reaching 80% with whole lists, intact fields and free renaming respectively: 0, 0, 3.

## 54 predictors without generation

| Domain | Cases | Action | Whole list | Intact fields | Added | Any names | Added | Missing pairs | Missing values |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| agenda | 24 | 23 | 15 | 17 | 2 | 20 | 3 | 6 | 3 |
| inbox | 20 | 20 | 17 | 18 | 1 | 19 | 1 | 3 | 2 |
| media | 20 | 19 | 9 | 10 | 1 | 16 | 6 | 10 | 4 |
| travel | 20 | 19 | 14 | 14 | 0 | 17 | 3 | 6 | 2 |
| local | 20 | 18 | 13 | 14 | 1 | 17 | 3 | 6 | 1 |
| general | 24 | 23 | 22 | 22 | 0 | 22 | 0 | 1 | 1 |
| all | 128 | 122 | 90 | 95 | 5 | 111 | 16 | 32 | 13 |

Domains reaching 80% with whole lists, intact fields and free renaming respectively: 2, 2, 6.

## All 57 methods

| Domain | Cases | Action | Whole list | Intact fields | Added | Any names | Added | Missing pairs | Missing values |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| agenda | 24 | 24 | 17 | 23 | 6 | 24 | 1 | 1 | 0 |
| inbox | 20 | 20 | 18 | 19 | 1 | 19 | 0 | 1 | 1 |
| media | 20 | 20 | 13 | 16 | 3 | 18 | 2 | 5 | 3 |
| travel | 20 | 20 | 16 | 16 | 0 | 19 | 3 | 4 | 1 |
| local | 20 | 20 | 16 | 17 | 1 | 19 | 2 | 3 | 1 |
| general | 24 | 23 | 22 | 22 | 0 | 22 | 0 | 1 | 1 |
| all | 128 | 127 | 102 | 113 | 11 | 121 | 8 | 15 | 7 |

Domains reaching 80% with whole lists, intact fields and free renaming respectively: 4, 6, 6.

All sources together lack an intact field on 14 requests. On 6, at least one value itself is unavailable.
Prioritize new extraction.
This is only a ceiling. No real selection quality follows.
