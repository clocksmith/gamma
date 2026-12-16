# One old contract, one model and an in-memory Grep fixture

Checked 3 separate continuations of the same scripted conversation per method. Short equipment check.

| Method | Exact | Excess reads | Blocked | Early and late letters | Setup ms | Warm ms median / p90 / max | Total s |
|---|---:|---:|---:|---|---:|---:|---:|
| parser | 3 | 0 | 0 | n/a | 0.00 | 0.12 / 0.78 / 0.78 | 0.0009 |
| before | 2 | 0 | 0 | CD | 7227.60 | 1416.32 / 1853.55 / 1853.55 | 11.8330 |
| activate | 1 | 0 | 0 | CD | 0.00 | 1461.06 / 1514.19 / 1514.19 | 4.3783 |
| hot | 2 | 0 | 0 | CD | 7287.45 | 1365.29 / 1831.14 / 1831.14 | 11.8051 |
| after | 2 | 0 | 0 | CD | 7109.74 | 1504.24 / 1724.33 / 1724.33 | 11.6634 |

Setup starts after the old 3,147-token history is established. It includes saving and checking a new prefix.
Warm includes cache restore, model decision, simulation and reset, or the parser and simulation alone.
All attempts cost time. A failed attempt has no time to a correct call.

| Policy | Processed prefix tokens | History image B | Process ms | Save ms | Check ms | Correct first attempt, cold median ms |
|---|---:|---:|---:|---:|---:|---:|
| chat | 3147 | 274,726,912 | 104117.34 | 293.19 | 3184.59 | n/a |
| before | 100 | 278,003,712 | 3819.47 | 299.76 | 3070.01 | 8822.14 |
| activate | 0 | 274,726,912 | 0.00 | 0.00 | 0.00 | 1461.06 |
| hot | 95 | 277,839,872 | 3749.45 | 367.92 | 3130.04 | 8630.69 |
| after | 100 | 278,003,712 | 3523.64 | 443.52 | 3098.91 | 8524.38 |

## Matched changes

* hot against parser won 0, lost 1.
* before against after won 0, lost 0.

## Continuing the first request

Choices F, A, F. Correct 3/3. Excess reads 0.
Cancellation cost 3421.49 ms plus 189.50 ms to restore and verify.
Active exchange 5584.01 ms. History audit 154.45 ms. Rebuilding 130 changed tokens and checking the state took 5779.59 ms.
Active and reprocessed history hashes equal False.
Letters C and D expected. Initial CD, continuing CD, restored CD.
With unrestricted first tokens, matches out of two are chat 2, before 2, activate 2, hot 2, after 2, thread 2, returned 2.
Kept 1/1 baseline successes on the GPU, 15/15 on CPU. All old logit hashes matched after removal.

## Additional costs

Training 349.81 s on CPU. Initial device load 49.80 s. Two bank inspections 13.61 s including one during load.
Attachment ms 0.33 / 3.55 / 3.97. Detachment ms 0.06 / 0.18 / 2.63.
Tracked GPU peak 13,512,629,600 B. Sampled RSS peak 9,852,280,832 B. Three simultaneous retained images 841,711,616 B.
Nonzero monitored GPU activity during 0 of 12 requests. Timings are descriptive.
