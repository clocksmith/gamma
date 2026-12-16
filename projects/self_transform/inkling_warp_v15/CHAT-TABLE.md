# One old contract, one model and an in-memory Grep fixture

Checked 36 separate continuations of the same scripted conversation per method. Known development examples.

| Method | Exact | Excess reads | Blocked | Early and late letters | Setup ms | Warm ms median / p90 / max | Total s |
|---|---:|---:|---:|---|---:|---:|---:|
| parser | 33 | 1 | 0 | n/a | 0.00 | 0.01 / 0.05 / 1.77 | 0.0028 |
| before | 25 | 0 | 5 | CD | 8235.03 | 1670.36 / 1919.22 / 2165.48 | 68.5278 |
| brief | 25 | 1 | 9 | CD | 7648.25 | 1383.95 / 1757.17 / 1912.21 | 58.6424 |
| full | 26 | 0 | 7 | CD | 112636.48 | 1376.40 / 1711.63 / 1848.59 | 163.3240 |
| bare | 16 | 0 | 2 | CD | 0.00 | 1398.73 / 1748.66 / 1927.56 | 52.4118 |
| four | 33 | 0 | 3 | CD | 10957.80 | 1422.92 / 1715.38 / 1910.91 | 63.1674 |
| hot | 26 | 0 | 5 | CD | 7318.38 | 1357.32 / 1762.13 / 1886.15 | 58.1429 |
| eighteen | 35 | 0 | 1 | CD | 22514.55 | 1440.89 / 1739.45 / 1941.75 | 75.7365 |
| activate | 13 | 0 | 2 | CD | 0.00 | 1429.73 / 1686.95 / 1794.97 | 52.2319 |
| after | 25 | 0 | 5 | CD | 7564.76 | 1372.05 / 1713.10 / 1821.61 | 58.6609 |

Setup starts after the old 3,147-token history is established. It includes saving and checking a new prefix.
Warm includes cache restore, model decision, simulation and reset, or the parser and simulation alone.
All attempts cost time. A failed attempt has no time to a correct call.

| Policy | Processed prefix tokens | History image B | Process ms | Save ms | Check ms | Correct first attempt, cold median ms |
|---|---:|---:|---:|---:|---:|---:|
| chat | 3147 | 274,726,912 | 107681.99 | 594.51 | 3362.71 | n/a |
| before | 100 | 278,003,712 | 4120.44 | 300.30 | 3775.04 | 9918.22 |
| brief | 95 | 277,839,872 | 3832.59 | 662.18 | 3110.59 | 9058.05 |
| full | 3242 | 277,839,872 | 109031.47 | 477.94 | 3120.17 | 114013.18 |
| bare | 0 | 274,726,912 | 0.00 | 0.00 | 0.00 | 1395.05 |
| four | 203 | 281,378,816 | 7344.39 | 423.74 | 3151.70 | 12379.41 |
| hot | 95 | 277,839,872 | 3775.28 | 386.37 | 3114.52 | 8692.16 |
| eighteen | 541 | 292,454,400 | 18756.18 | 491.54 | 3230.00 | 23956.80 |
| activate | 0 | 274,726,912 | 0.00 | 0.00 | 0.00 | 1430.55 |
| after | 100 | 278,003,712 | 4078.64 | 286.74 | 3162.96 | 8940.44 |

## Matched changes

* activate against bare won 0, lost 3.
* hot against brief won 4, lost 3.
* hot against full won 3, lost 3.
* hot against parser won 0, lost 7.
* before against after won 0, lost 0.

## Continuing the first request

Choices F, A, F. Correct 3/3. Excess reads 0.
Cancellation cost 3393.40 ms plus 189.94 ms to restore and verify.
Active exchange 5645.46 ms. History audit 146.23 ms. Rebuilding 130 changed tokens and checking the state took 5387.61 ms.
Active and reprocessed history hashes equal False.
Letters C and D expected. Initial CD, continuing CD, restored CD.
With unrestricted first tokens, matches out of two are chat 2, before 2, brief 2, full 2, bare 2, four 2, hot 2, eighteen 2, activate 2, after 2, thread 2, returned 2.
Kept 15/15 baseline successes on the GPU, 15/15 on CPU. All old logit hashes matched after removal.

## Additional costs

Training 349.81 s on CPU. Initial device load 51.95 s. Two bank inspections 13.53 s including one during load.
Attachment ms 0.31 / 3.61 / 6.07. Detachment ms 0.05 / 0.07 / 0.54.
Tracked GPU peak 13,512,629,600 B. Sampled RSS peak 9,804,402,688 B. Three simultaneous retained images 841,711,616 B.
Nonzero monitored GPU activity during 0 of 324 requests. Timings are descriptive.

## Per-request exactness

Order is the one-based position in search.inputs. Each 1 is a correct simulated action.

| Method | First twelve | Next twelve | Last twelve |
|---|---|---|---|
| parser | 111111011101 | 111101111111 | 111111111111 |
| before | 111011111111 | 111111111111 | 100000000001 |
| brief | 111111111101 | 111101111111 | 110000000001 |
| full | 010111111111 | 111101111111 | 110011000001 |
| bare | 000000000000 | 110010010110 | 111111111001 |
| four | 111111111111 | 111111111111 | 110010111111 |
| hot | 011111010101 | 111101111111 | 111011001001 |
| eighteen | 111111111111 | 111111111111 | 111011111111 |
| activate | 000000000000 | 000010010100 | 111111111001 |
| after | 111011111111 | 111111111111 | 100000000001 |
