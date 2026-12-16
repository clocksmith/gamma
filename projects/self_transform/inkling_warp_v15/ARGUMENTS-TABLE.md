# What can a perfect renaming of the answers repair?

| Policy | Valid | Right action | Arity | Names | Values | Values unordered | Fields | Complete | Right action, wrong fields |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| catalog | 118 | 92 | 64 | 39 | 26 | 32 | 20 | 19 | 73 |
| atlas | 125 | 115 | 92 | 63 | 62 | 72 | 54 | 51 | 64 |
| near | 127 | 118 | 93 | 70 | 73 | 77 | 61 | 59 | 59 |

| Domain | Cases | Any complete | Any fields | Any values | Unordered only | Right count only | Wrong count or invalid |
|---|---:|---:|---:|---:|---:|---:|---:|
| agenda | 24 | 11 | 12 | 14 | 2 | 4 | 4 |
| inbox | 20 | 13 | 13 | 15 | 1 | 1 | 3 |
| media | 20 | 9 | 9 | 10 | 2 | 3 | 5 |
| travel | 20 | 10 | 10 | 12 | 2 | 4 | 2 |
| local | 20 | 12 | 12 | 14 | 1 | 3 | 2 |
| general | 24 | 16 | 17 | 20 | 0 | 4 | 0 |
| all | 128 | 71 | 73 | 85 | 8 | 19 | 16 |

The policy scores for field count, names and values require a complete valid call. Names and values count exact ordered lists, irrespective of action.
The lower table grants a different, answer-aware choice for each case. Its last three columns partition the misses on ordered values.
