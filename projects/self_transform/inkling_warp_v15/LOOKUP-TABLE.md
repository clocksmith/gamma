# When the application knows previous field values

Compressed list of 192 teaching examples, 5,111 bytes before integrity checks.

| Method | Dictionary | Original | Insert | Rename | Either | Replace |
|---|---|---:|---:|---:|---:|---:|
| near | action | 68 | 71 (+3, −0) | 69 (+1, −0) | 72 (+4, −0) | 69 (+4, −3) |
| near | domain | 68 | 72 (+4, −0) | 70 (+2, −0) | 74 (+6, −0) | 73 (+8, −3) |
| near | fallback | 68 | 72 (+5, −1) | 70 (+2, −0) | 74 (+7, −1) | 72 (+9, −5) |
| shared | action | 63 | 65 (+3, −1) | 64 (+1, −0) | 66 (+4, −1) | 66 (+6, −3) |
| shared | domain | 63 | 65 (+3, −1) | 64 (+2, −1) | 67 (+6, −2) | 69 (+11, −5) |
| shared | fallback | 63 | 66 (+5, −2) | 64 (+3, −2) | 68 (+9, −4) | 70 (+15, −8) |
| atlas | action | 60 | 62 (+3, −1) | 60 (+0, −0) | 62 (+3, −1) | 61 (+3, −2) |
| atlas | domain | 60 | 62 (+3, −1) | 60 (+1, −1) | 62 (+4, −2) | 64 (+7, −3) |
| atlas | fallback | 60 | 62 (+4, −2) | 60 (+2, −2) | 62 (+6, −4) | 65 (+10, −5) |
| catalog | action | 36 | 42 (+7, −1) | 36 (+0, −0) | 42 (+7, −1) | 41 (+8, −3) |
| catalog | domain | 36 | 42 (+7, −1) | 37 (+1, −0) | 44 (+9, −1) | 42 (+10, −4) |
| catalog | fallback | 36 | 42 (+7, −1) | 37 (+1, −0) | 44 (+9, −1) | 42 (+10, −4) |

Each entry gives complete answers, gains and losses against the unmodified method.

## Upper limits with every correct answer supplied to the selector

| Predictions | Whole | Recombine | Add known pairs | Free labels | Perfect action | All labels |
|---|---:|---:|---:|---:|---:|---:|
| near | 68 | 73 | 88 | 99 | 105 | 105 |
| shared | 63 | 65 | 85 | 93 | 104 | 105 |
| atlas | 60 | 64 | 77 | 86 | 95 | 96 |
| catalog | 36 | 42 | 62 | 71 | 95 | 96 |
| near+shared | 80 | 85 | 100 | 110 | 114 | 115 |
| near+shared+atlas | 82 | 88 | 102 | 112 | 115 | 116 |
| near+shared+atlas+catalog | 83 | 91 | 104 | 112 | 115 | 116 |

Among 128 open calls, 54 had at least one value in support, 24 had every value and 22 had every role and value pair.
