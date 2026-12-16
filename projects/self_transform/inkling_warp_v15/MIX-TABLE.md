# Two token distributions at a common answer prefix

A uses examples. B uses the edit. C uses both. Unmixed scores 35, 24, 37. Minimum required 42/64.

| Pair | Coefficients | Mean | Fit maximum | Rounded | Excluded domains | By domain |
|---|---|---:|---:|---:|---:|---|
| AB | 1 | 34 | 37 | 37 | 35 | 6, 7, 4, 2, 7, 9 |
| AB | 3 | 34 | 37 | 36 | 32 | 6, 6, 3, 2, 6, 9 |
| AC | 1 | 35 | 38 | 38 | 34 | 6, 6, 4, 2, 6, 10 |
| AC | 3 | 35 | 39 | 38 | 33 | 6, 5, 4, 2, 6, 10 |
| BC | 1 | 33 | 38 | 38 | 35 | 7, 6, 5, 3, 6, 8 |
| BC | 3 | 33 | 39 | 38 | 34 | 4, 6, 5, 4, 6, 9 |

Selected by excluded domains, AB with 1 coefficient(s). Stop.
Full validation fit (FP32) 0x1.e19edc0000000p-3.
Direct checks on three-choice ties and transitions, 26973.
Counts are correct whole paths on 64 validation prompts. Fit maxima use their answers. Held domains are in the usual order. No cache or latency measurement.
