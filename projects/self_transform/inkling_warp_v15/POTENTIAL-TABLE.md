# Prospective field scores on the 64 known validation requests

Pure early reader, 28 greedy paths. Reconstructed coefficients, 2413290 bytes.

| Source | Shift | Gain | Correct /64 | Won | Lost | Action tokens | Name tokens | Value stage | Mean loss |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| near | base | 0.0 | 35 | 0 | 0 | 108 | 93 | 178 | 0.49204 |
| near | field | 0.25 | 35 | 0 | 0 | 108 | 92 | 178 | 0.48414 |
| near | field | 0.5 | 34 | 0 | 1 | 108 | 92 | 178 | 0.48090 |
| near | field | 1.0 | 35 | 1 | 1 | 108 | 96 | 178 | 0.48471 |
| near | linked | 0.25 | 35 | 0 | 0 | 108 | 92 | 178 | 0.47851 |
| near | linked | 0.5 | 34 | 1 | 2 | 108 | 92 | 179 | 0.47424 |
| near | linked | 1.0 | 38 | 5 | 2 | 108 | 96 | 181 | 0.48473 |
| near | all | 0.25 | 35 | 0 | 0 | 108 | 92 | 178 | 0.47829 |
| near | all | 0.5 | 34 | 1 | 2 | 108 | 92 | 179 | 0.47403 |
| near | all | 1.0 | 38 | 5 | 2 | 108 | 96 | 181 | 0.48500 |
| near | Stop | | | | | | | | |
| shared | base | 0.0 | 24 | 0 | 0 | 105 | 83 | 174 | 0.45944 |
| shared | field | 0.25 | 28 | 4 | 0 | 105 | 89 | 174 | 0.42766 |
| shared | field | 0.5 | 29 | 5 | 0 | 105 | 94 | 174 | 0.41689 |
| shared | field | 1.0 | 31 | 7 | 0 | 105 | 96 | 174 | 0.42431 |
| shared | linked | 0.25 | 30 | 6 | 0 | 105 | 89 | 178 | 0.41080 |
| shared | linked | 0.5 | 32 | 8 | 0 | 105 | 94 | 180 | 0.39602 |
| shared | linked | 1.0 | 33 | 9 | 0 | 105 | 96 | 181 | 0.41303 |
| shared | all | 0.25 | 31 | 7 | 0 | 106 | 89 | 178 | 0.40694 |
| shared | all | 0.5 | 33 | 9 | 0 | 106 | 94 | 180 | 0.39032 |
| shared | all | 1.0 | 35 | 11 | 0 | 107 | 96 | 181 | 0.40731 |
| shared | Stop | | | | | | | | |
| combined | base | 0.0 | 37 | 0 | 0 | 108 | 97 | 181 | 0.35501 |
| combined | field | 0.25 | 37 | 0 | 0 | 108 | 97 | 181 | 0.34661 |
| combined | field | 0.5 | 37 | 0 | 0 | 108 | 100 | 181 | 0.34483 |
| combined | field | 1.0 | 35 | 0 | 2 | 108 | 98 | 181 | 0.35466 |
| combined | linked | 0.25 | 38 | 1 | 0 | 108 | 97 | 181 | 0.34507 |
| combined | linked | 0.5 | 38 | 1 | 0 | 108 | 100 | 180 | 0.34672 |
| combined | linked | 1.0 | 37 | 3 | 3 | 108 | 98 | 182 | 0.37196 |
| combined | all | 0.25 | 38 | 1 | 0 | 108 | 97 | 181 | 0.34451 |
| combined | all | 0.5 | 38 | 1 | 0 | 108 | 100 | 180 | 0.34606 |
| combined | all | 1.0 | 37 | 3 | 3 | 108 | 98 | 182 | 0.37209 |
| combined | Stop | | | | | | | | |

Seconds by policy including capture and projection checks, near 506.78, shared 194.01, combined 508.02.
Total 1310.79 s. Peak 21,175,168 KiB. All three recoveries matched.
