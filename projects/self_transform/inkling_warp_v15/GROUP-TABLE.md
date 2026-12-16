# One additional pass over the 192 training calls

| Program | Update | Train /192 | Validation /64 | Sum exact probabilities /64 | Varied whole groups | Varied partial groups |
|---|---|---:|---:|---:|---:|---:|
| plain | initial | 80 | 24 | 15.641 | 38.61% | 68.07% |
| plain | token | 88 | 27 | 18.870 | 36.33% | 58.91% |
| plain | whole | 82 | 24 | 19.344 | 30.33% | 45.29% |
| plain | stair | 69 | 21 | 18.668 | 28.09% | 41.07% |
| focused | initial | 74 | 18 | 13.956 | 31.95% | 65.71% |
| focused | token | 78 | 23 | 15.484 | 34.46% | 65.12% |
| focused | whole | 82 | 21 | 17.288 | 23.92% | 37.32% |
| focused | stair | 72 | 23 | 19.869 | 19.20% | 24.99% |

Greedy counts require every decision on the correct history. Probability sums and group rates use temperature one.
Original hashes matched for every feature and target batch. Enumeration error 5.34e-16.
Worker time 791.47 s, peak 20,814,540 KiB.
Stop. Neither group objective passed the validation rule.
