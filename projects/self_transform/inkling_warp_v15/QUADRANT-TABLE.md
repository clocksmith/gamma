# Energy in a checkpoint-derived basis

All numbers are percentages pooled over the relevant tensors before division. The final column for the three bases is an upper bound with arbitrary per-input scores. For the original factors it is the actual fraction of squared output error removed relative to zero. The original factors also use an actual reconstruction for movement.

| Sites | Source | Base | Movement | Rounded movement | Response |
|---|---|---:|---:|---:|---:|
| Q | neighbor | 0.489466 | 0.006210 | 0.006209 | 0.977213 |
| Q | random | 0.002787 | 0.003147 | 0.003147 | 0.888394 |
| Q | principal | 3.884869 | 0.006004 | 0.006004 | 0.977213 |
| Q | original factors | — | — | 99.919837 | 99.997795 |
| K | neighbor | 0.578161 | 0.020690 | 0.020688 | 3.219847 |
| K | random | 0.008264 | 0.010110 | 0.010109 | 2.916487 |
| K | principal | 5.807338 | 0.021639 | 0.021638 | 3.219847 |
| K | original factors | — | — | 99.915967 | 99.996969 |
| V | neighbor | 0.254466 | 0.028797 | 0.028795 | 2.799641 |
| V | random | 0.008704 | 0.009490 | 0.009489 | 2.689967 |
| V | principal | 5.242183 | 0.030330 | 0.030327 | 2.799641 |
| V | original factors | — | — | 99.915947 | 99.998293 |
| all | neighbor | 0.460205 | 0.012576 | 0.012575 | 1.505216 |
| all | random | 0.005066 | 0.005342 | 0.005341 | 1.394183 |
| all | principal | 4.540825 | 0.012866 | 0.012865 | 1.505216 |
| all | original factors | — | — | 99.918548 | 99.997816 |

Eligibility for this neighboring basis — fail / fail / fail / pass (movement, lead over random, output span, rounding).

Elapsed time was 152.72 s. Peak process RSS was 22,099,120 KiB. Sampled inputs occupied 87,588,864 bytes. The reference copy for subtraction took 1,132,462,080 bytes.
