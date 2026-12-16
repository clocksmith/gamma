# Continuous GPU generation on development requests

All base fact decisions match the CPU.

| Program | Native /16 | Translated or native /16 | CPU facts /15 | GPU facts /15 | Texts same as CPU | Passed on CPU only | Passed on GPU only |
|---|---:|---:|---:|---:|---:|---|---|
| fresh | 16 | 16 | 15 | 15 | 15 | — | — |
| timed | 16 | 16 | 15 | 15 | 16 | — | — |
| shots | 16 | 16 | 15 | 15 | 16 | — | — |

| Program | Input tokens | Output tokens | Bind ms | Detach ms | 16 requests s | Mean time to first logits s | Uploaded GB | Peer engine ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| fresh | 1303 | 684 | 0.36 | 0.10 | 202.415 | 3.413 | 413.533 | 0.0 |
| timed | 1303 | 671 | 3.04 | 0.11 | 196.874 | 3.346 | 408.674 | 0.0 |
| shots | 8183 | 656 | 0.00 | 0.00 | 445.065 | 19.090 | 1088.431 | 889.3 |

Load 60.44 s. Peak tracked GPU buffers 13,514,575,184 B. Highest sampled process RSS 9,733,394,432 B. Time for 96 single-position factual checks 196.83 s.

Fixed order on a shared device. No cache carried across requests. These times include instrumented expert transfers and logit checks. No speed ranking. Facts use the bare factual prompts, including in the demonstration arm.
