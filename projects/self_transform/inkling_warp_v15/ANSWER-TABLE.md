# Complete call score from one ordinary prefix pass

| Setting | Actions | Fields | Complete | Max B per desk | Six desks B | Quadratic error | Flips |
|---|---:|---:|---:|---:|---:|---:|---:|
| 192-plain-float | 106 | 56 | 49 | 267,836 | 1,320,568 | 0.00 | 0 |
| 192-plain-sign | 108 | 39 | 33 | 9,040 | 44,436 | 171.66 | 0 |
| 192-plain-balanced | 106 | 54 | 45 | 9,040 | 44,436 | 91.30 | 16,033 |
| 192-plain-ternary | 103 | 50 | 41 | 14,057 | 69,175 | 76.94 | 0 |
| 192-context-float | 106 | 53 | 46 | 267,836 | 1,320,568 | 0.00 | 0 |
| 192-context-sign | 108 | 35 | 30 | 9,040 | 44,436 | 162.52 | 0 |
| 192-context-balanced | 106 | 50 | 42 | 9,040 | 44,436 | 90.20 | 16,601 |
| 192-context-ternary | 103 | 48 | 39 | 14,057 | 69,175 | 72.96 | 0 |
| 256-plain-float | 109 | 57 | 51 | 277,067 | 1,357,499 | 0.00 | 0 |
| 256-plain-sign | 113 | 39 | 34 | 9,347 | 45,671 | 249.45 | 0 |
| 256-plain-balanced | 111 | 49 | 44 | 9,347 | 45,671 | 118.47 | 16,597 |
| 256-plain-ternary | 110 | 46 | 42 | 14,537 | 71,102 | 108.82 | 0 |
| 256-context-float | 109 | 55 | 48 | 277,067 | 1,357,499 | 0.00 | 0 |
| 256-context-sign | 113 | 38 | 33 | 9,347 | 45,671 | 237.40 | 0 |
| 256-context-balanced | 111 | 48 | 42 | 9,347 | 45,671 | 118.22 | 17,121 |
| 256-context-ternary | 110 | 46 | 41 | 14,537 | 71,102 | 114.12 | 0 |

| Setting | Gained vs sign | Lost vs sign | Gained vs ternary | Lost vs ternary | Gained vs float | Lost vs float |
|---|---:|---:|---:|---:|---:|---:|
| 192-plain-balanced | 14 | 2 | 5 | 1 | 1 | 5 |
| 192-context-balanced | 14 | 2 | 5 | 2 | 2 | 6 |
| 256-plain-balanced | 11 | 1 | 3 | 1 | 0 | 7 |
| 256-context-balanced | 12 | 3 | 6 | 5 | 2 | 8 |

A setting is a global choice. The correct domain is supplied in every case.
