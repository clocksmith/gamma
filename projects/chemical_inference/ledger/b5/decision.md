# Study B5 digital control

**Shared-checkout development evidence.** The compiled heuristic makes the open 48-spin, single-pass G3 comparison fall below tenfold under the existing favorable cost arithmetic. At a modeled per-instance miss probability of 0.001, the measured restart batches took at most 12.8–17.0 ms across the five instances. The fastest of three same-host B1 ground-only runs per instance took 477–517 ms. The paired speedups were 28.5–40.4 times. A second comparison charged a new process for every restart and targeted a joint miss probability of 0.001 across all five instances. That challenge still left the old chemistry factor below ten on every row.

## 48-spin results

| B1 seed | Ground hits / 256 | Simultaneous lower hit rate | Confidence-based starts at 0.001 | Measured batch maximum, ms | Same-host B1 fastest, ms | Adjusted legacy factor upper estimate | Cold joint-budget maximum, ms | Cold legacy factor upper estimate |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 110 | 0.3460 | 17 | 13.20 | 512.81 | 0.85 | 77.56 | 4.96 |
| 2 | 116 | 0.3685 | 16 | 12.80 | 517.48 | 0.80 | 76.96 | 4.80 |
| 3 | 84 | 0.2508 | 24 | 17.01 | 485.57 | 1.13 | 116.74 | 7.75 |
| 4 | 110 | 0.3460 | 17 | 13.55 | 506.81 | 0.85 | 85.89 | 5.37 |
| 5 | 94 | 0.2870 | 21 | 14.55 | 477.02 | 0.96 | 104.43 | 6.87 |

Each legacy factor estimate gives that row the largest original factor of 10.7, then multiplies by the ratio of the measured B5 latency to that row's original B1 ground time. This favors chemistry and uses the original, faster B1 timings as the denominator. The tenfold break-even B5 latency was approximately 151–160 ms per row. Even the cold challenge at 19–30 starts per instance reached at most 117 ms. The same-host speedup under that challenge was 4.16–6.72 times. At the ledger's assumed USD 0.1 per core-hour, the 17.01 ms and 116.74 ms maxima imply about USD 4.7e-7 and USD 3.2e-6 respectively using wall time. Dollar values transfer the ledger's pricing assumption to this host.

The G3 estimate keeps its favorable one-read arithmetic for chemistry and uses the 0.001 digital miss target. This makes the comparison a sensitivity test of the open single-pass row. It supplies no physical measurements and leaves costs of dosing, cross-talk, copying, and any extrapolation beyond the B1 family unresolved.

## Fixed-instance reliability and larger sizes

| Spins | Ground hits per 256, five-instance range | Simultaneous lower hit rates | Point-estimate starts | Confidence-based starts | Maximum observed wall time at the confidence-based count |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 48 | 84–116 | 25.08–36.85% | 12–18 | 16–24 | 12.8–17.0 ms across rows |
| 64 | 42–73 | 10.67–21.17% | 21–39 | 30–62 | 24.4–44.1 ms across rows |
| 96 | 14–93 | 2.35–28.33% | 16–123 | 21–291 | 26.6–259.5 ms across rows, including the follow-up |

Each case had 256 fixed-budget starts. One start used (512n) Metropolis proposals and (16(n+m)) polish proposals, for (560n) on the B1 four-regular graphs. The solver received only the graph, milli-unit coefficients, and 64-bit seeds. An independent integer rescore decided hits and selected the best output from each process batch.

One-sided exact binomial lower limits use 0.05/15 per case for at least 95% simultaneous confidence over the 15 fixed instances. Given independent uniformly seeded restarts and a valid lower limit (L), the smallest count (r) satisfying ((1-L)^r leq 0.001) sets the per-instance budget. A joint miss budget of 0.001 per five-instance size allocates 0.0002 to each instance and uses the union bound. Both calculations are conditional on the fixed instances and the independent-seed model. The five public instances per size provide no confidence bound for unseen graphs. Three successful replay timings per row do not measure a 0.001 failure rate.

At 96 spins, seed 3 required the most restarts. Its 14 hits gave a 2.35% lower hit rate. The primary timing cap was 256 starts per process, so the separately specified challenge measured the 291-start budget directly at up to 259.5 ms and the 358-start joint budget at up to 314.1 ms. All six challenge batches returned a ground state. The 64- and 96-spin references come from B1's exact records and independently rescored witnesses. Only the 48-spin exact solver was rerun on Orin.

## Evidence and replay

- [benchmark.py](benchmark.py) freezes the solver, executable, references, independent seed stream, scoring, and cost rule before running. [test_benchmark.py](test_benchmark.py) passed seven fixture and reference checks. The executable was rebuilt on Orin using g++ 11.4.0 with `-std=c++17 -O3`. The SHA-256 values are in [report.json](report.json). The pre-score manifest hash was `4c58640265a2bfabe20afc2a6d5644eb914ce51bf0334c6221e300142f34e8a8`. The reviewed solver source hash was `0b0d0ed40fb4099116c49035e94dcff5a11a92cc4982691d75110e109d00c2cd`.
- Timing charges ready-graph and seed serialization, process launch and setup, solver input and output, restart work, independent scoring, and selecting and encoding one answer. It records wall time and combined parent/child CPU time. Input generation, known-answer preparation, build, and evidence writing are offline. The same-host control uses B1's plain-Python min-fill, bounds and exact search path and stops once it has proved and returned a ground state.
- The report retains 3,840 assignment masks and integer gap histograms. A separate weighted-cut calculation reproduced every recorded score class, the 15 confidence endpoints, and the 30 restart counts. Fresh-process replays plus reordered and duplicate seeds reproduced the original assignments. Primary and follow-up campaigns used 15.88 CPU seconds total.
- The follow-up preserves the primary data and uses separate seed domains recorded in the report. With the same executable and references, generate starts with `seeds_for(case, purpose, count, repeat)` for repeats 0 through 2. Invoke once per seed for the cold 48-spin runs, then select and encode the best result within the timer. Invoke once per whole seed list for each 96-spin batch. Independently rescore every returned assignment. Timing maxima are observed across three measurements and are subject to machine load.

The result revises the digital side of the [G3 single-pass comparison](../../G3.md#what-decides-pooled-ising-search-from-48-spins-up) for these B1 instances. A comparison of end-to-end physical and digital inference would still require matched outcomes and measured costs on both sides.
