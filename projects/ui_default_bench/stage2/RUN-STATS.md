# Stage 2: every run's numbers

Four runs per starter. Each row gives the four runs in round order, then their median, mean
and 75th percentile (inclusive method, so close to the second-highest run). Printed by
[run_stats.py](run_stats.py) from the archived run records named in [RESULT.md](RESULT.md#raw-records).
"Three steps" sums the build and both changes for one run. The heap, listener and node counts
are the last of three samples taken during the timing run.

| Measure | Starter | Run 1 | Run 2 | Run 3 | Run 4 | Median | Mean | 75th pct |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Output tokens, three steps | Vanilla | 62,037 | 59,648 | 69,338 | 66,414 | 64,226 | 64,359 | 67,145 |
| Output tokens, three steps | React | 68,203 | 76,867 | 71,577 | 71,731 | 71,654 | 72,094 | 73,015 |
| All tokens processed, three steps | Vanilla | 1,252,194 | 1,321,373 | 2,010,802 | 1,337,611 | 1,329,492 | 1,480,495 | 1,505,909 |
| All tokens processed, three steps | React | 1,680,225 | 2,022,291 | 1,191,016 | 1,951,578 | 1,815,902 | 1,711,278 | 1,969,256 |
| Lines added, three steps | Vanilla | 1,291 | 1,263 | 1,323 | 1,348 | 1,307 | 1,306 | 1,329 |
| Lines added, three steps | React | 1,645 | 1,804 | 1,750 | 1,708 | 1,729 | 1,727 | 1,764 |
| Agent turns, three steps | Vanilla | 31 | 29 | 39 | 31 | 31 | 32 | 33 |
| Agent turns, three steps | React | 34 | 37 | 29 | 40 | 36 | 35 | 38 |
| Agent working seconds, three steps | Vanilla | 919.2 | 827.0 | 1,077.6 | 968.8 | 944.0 | 948.1 | 996.0 |
| Agent working seconds, three steps | React | 929.3 | 1,075.3 | 853.3 | 955.9 | 942.6 | 953.5 | 985.8 |
| Cost in USD, three steps | Vanilla | 1.48 | 1.43 | 1.63 | 1.54 | 1.51 | 1.52 | 1.56 |
| Cost in USD, three steps | React | 1.64 | 1.81 | 1.61 | 1.67 | 1.65 | 1.68 | 1.71 |
| Output tokens, build | Vanilla | 29,122 | 27,829 | 34,473 | 31,168 | 30,145 | 30,648 | 31,994 |
| Output tokens, build | React | 30,810 | 36,825 | 35,512 | 30,096 | 33,161 | 33,311 | 35,840 |
| Lines added, build | Vanilla | 893 | 847 | 859 | 912 | 876 | 878 | 898 |
| Lines added, build | React | 1,101 | 1,206 | 1,188 | 1,122 | 1,155 | 1,154 | 1,192 |
| Output tokens, first change | Vanilla | 19,797 | 19,862 | 22,185 | 21,901 | 20,882 | 20,936 | 21,972 |
| Output tokens, first change | React | 23,102 | 23,852 | 20,914 | 24,171 | 23,477 | 23,010 | 23,932 |
| Lines added, first change | Vanilla | 237 | 260 | 283 | 267 | 264 | 262 | 271 |
| Lines added, first change | React | 319 | 338 | 306 | 356 | 328 | 330 | 342 |
| Output tokens, second change | Vanilla | 13,118 | 11,957 | 12,680 | 13,345 | 12,899 | 12,775 | 13,175 |
| Output tokens, second change | React | 14,291 | 16,190 | 15,151 | 17,464 | 15,670 | 15,774 | 16,508 |
| Lines added, second change | Vanilla | 161 | 156 | 181 | 169 | 165 | 167 | 172 |
| Lines added, second change | React | 225 | 260 | 256 | 230 | 243 | 243 | 257 |
| Gzipped JavaScript bytes, finished app | Vanilla | 10,690 | 10,147 | 10,975 | 10,727 | 10,708 | 10,635 | 10,789 |
| Gzipped JavaScript bytes, finished app | React | 76,142 | 76,657 | 76,267 | 76,542 | 76,404 | 76,402 | 76,571 |
| JavaScript bytes, finished app | Vanilla | 27,354 | 25,244 | 27,339 | 27,500 | 27,346 | 26,859 | 27,390 |
| JavaScript bytes, finished app | React | 243,999 | 245,078 | 243,965 | 245,032 | 244,516 | 244,518 | 245,044 |
| Gzipped total bytes, finished app | Vanilla | 14,030 | 11,243 | 14,373 | 14,058 | 14,044 | 13,426 | 14,137 |
| Gzipped total bytes, finished app | React | 79,123 | 79,584 | 79,286 | 79,499 | 79,392 | 79,373 | 79,520 |
| Cold ready ms, finished app | Vanilla | 132.1 | 162.6 | 132.7 | 154.2 | 143.4 | 145.4 | 156.3 |
| Cold ready ms, finished app | React | 200.1 | 203.5 | 198.4 | 181.1 | 199.2 | 195.8 | 200.9 |
| Typing delay p75 ms, finished app | Vanilla | 29.3 | 29.9 | 29.7 | 29.9 | 29.8 | 29.7 | 29.9 |
| Typing delay p75 ms, finished app | React | 29.7 | 29.3 | 31.0 | 29.3 | 29.5 | 29.8 | 30.0 |
| Typing delay p95 ms, finished app | Vanilla | 33.0 | 32.4 | 32.7 | 33.9 | 32.9 | 33.0 | 33.2 |
| Typing delay p95 ms, finished app | React | 33.0 | 33.4 | 33.3 | 33.2 | 33.2 | 33.2 | 33.3 |
| JavaScript heap MB after timing, finished app | Vanilla | 3.13 | 3.05 | 3.10 | 3.10 | 3.10 | 3.09 | 3.11 |
| JavaScript heap MB after timing, finished app | React | 4.30 | 4.39 | 4.35 | 4.44 | 4.37 | 4.37 | 4.40 |
| Event listeners, finished app | Vanilla | 32 | 32 | 32 | 32 | 32 | 32 | 32 |
| Event listeners, finished app | React | 246 | 246 | 246 | 246 | 246 | 246 | 246 |
| DOM nodes, finished app | Vanilla | 383 | 431 | 359 | 357 | 371 | 382 | 395 |
| DOM nodes, finished app | React | 317 | 347 | 352 | 342 | 344 | 340 | 348 |
