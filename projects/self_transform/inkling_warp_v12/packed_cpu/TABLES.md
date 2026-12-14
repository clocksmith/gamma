# Verification with generated, full-size matrices

A switch changes a single set of three 2,304 by 3,072 projections. The table uses milliseconds. Each line covers 25 repeats of four operations, alternating the two installation orders across repeats. The clock starts before packet parsing and ends after checking the digest. P90 and p99 are order statistics 90 and 99 in increasing order.

| CPU | Check | Median | P90 | P99 | Max | Under 20 ms /100 | Install | Add | Peel | Return |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| arm64 / 1 | single | 145.56 | 305.44 | 309.24 | 309.27 | 0 | 145.36 | 145.53 | 303.02 | 144.33 |
| arm64 / 1 | double | 173.11 | 331.44 | 336.27 | 336.82 | 0 | 172.93 | 173.21 | 330.02 | 171.73 |
| x86_64 / 6 | single | 8.42 | 14.45 | 17.63 | 20.11 | 99 | 8.34 | 8.42 | 14.41 | 8.27 |
| x86_64 / 6 | double | 14.22 | 20.23 | 28.36 | 28.52 | 75 | 14.14 | 14.22 | 20.17 | 14.07 |

The last four columns are separate medians for first install, stacking the second, removing the first with the second kept, and removing the second. A single check requires exclusive ownership. The double path additionally verifies the incoming image. No duration is dropped.

| CPU | Check | Range proved /100 | Input ms | Write and leaf hashes ms | Oracle s | Setup s | Parameter bytes |
|---|---|---:|---:|---:|---:|---:|---:|
| arm64 / 1 | single | 100 | 0.00 | 145.28 | 3.143 | 0.104 | 90,072 |
| arm64 / 1 | double | 100 | 27.39 | 145.44 | 3.143 | 0.104 | 90,072 |
| x86_64 / 6 | single | 100 | 0.00 | 8.12 | 2.103 | 0.082 | 90,072 |
| x86_64 / 6 | double | 100 | 5.81 | 8.09 | 2.103 | 0.082 | 90,072 |

Each host paid the oracle and setup cost once. Parameter bytes are peak expanded numerical command storage reported by the executor. The hash leaves occupy 13,824 bytes. The inputs contain negative zeros, off-grid and out-of-range values. Every requested state was registered via the separate scalar path. No Inkling prediction was measured.
