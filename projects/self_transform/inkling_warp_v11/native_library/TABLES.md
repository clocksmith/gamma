# Three reversible programs in one set of projections

The bank always contains all three numerical adapters in an installed state. The mask selects which products are applied. The two paths visit all seven nonempty masks. BC occurs twice and must be identical from ABC and from the base.

## Source verification and lossless reduction

| Key | Public numerical release | Array bytes | Shortest | Bytes | Read (s) | Prepare (s) |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| A | [sergiogmn/Inkling-2-Mini-Cyber-LoRA](https://huggingface.co/sergiogmn/Inkling-2-Mini-Cyber-LoRA/tree/b16b94397a8a44ba65c8695568fcac12e81ca1df) | 6,881,280 | XZ planes | 5,799,064 | 4.27 | 4.52 |
| B | [AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA](https://huggingface.co/AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA/tree/9abe79568bf21dd60ca23ee98b8007c7b766fddc) | 26,738,688 | DEFLATE planes | 22,552,551 | 25.66 | 19.76 |
| C | [Chris0105/Inkling-2-Mini-AntiLoop-LoRA](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee) | 34,996,224 | DEFLATE planes | 24,089,502 | 20.63 | 27.91 |

| Method applied separately to each release | Total bytes |
| --- | ---: |
| raw | 68,616,192 |
| DEFLATE | 58,527,440 |
| DEFLATE planes | 52,452,045 |
| XZ | 56,297,004 |
| XZ planes | 52,538,264 |
| Best per release | 52,441,117 |
| With three 46-byte records | 52,441,255 |
| Optimistic one bit on every pair | 38,928,384 |

The bank holds 68,616,192 raw adapter bytes. A second copy of the starting projections would take 1,245,708,288 bytes. A deployment with external factors has the option of retrieving them again (68,690,176 bytes of published tensor files), or retaining the compressed program and an inverse index. The index alone is shown below. Neither the decoder software nor the schema shared across releases is included in the bank. The byte comparison excludes provenance digests held by the experimenter.

## Space available inside active weights

All counts describe the conditional ternary code. Pairs counts the usable pairs under the fixed interval rule. Net bytes excludes 133 bytes per strip for headers. The available bytes across strips need to cover the framed bank, local inverse ranks and their padding. Spare is the smallest free byte count among strips. External is the number of bytes needed for just the ordinary-merge correction, pooling all inverse choices across all sites, separately from the numerical adapters.

| Mask | Pairs | Used | Net bytes | Inverse bits | Stored bytes | Spare | External |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 311,036,598 | 268,060,416 | 61,010,748 | 375,546 | 47,703 | 1,910 | 7,669 |
| AB | 311,125,390 | 268,452,768 | 61,027,126 | 1,037,616 | 131,101 | 1,930 | 20,315 |
| ABC | 311,178,164 | 268,573,248 | 61,035,961 | 1,194,580 | 151,042 | 1,942 | 21,510 |
| BC | 311,178,339 | 268,456,896 | 61,036,189 | 1,005,035 | 127,362 | 1,942 | 14,424 |
| C | 311,178,200 | 268,187,232 | 61,036,569 | 484,135 | 62,259 | 2,002 | 430 |
| B | 311,125,369 | 268,329,696 | 61,027,031 | 841,635 | 106,601 | 1,930 | 13,112 |
| AC | 311,178,277 | 268,345,152 | 61,036,436 | 742,794 | 94,587 | 2,002 | 8,328 |

Each active state uses 3,936 strips, for 523,488 header bytes inside the arrays. There is no separately retained factor or origin index between calls. A copy of the publication on disk or on a server still exists. At the root the method returns all three programs.

## Physical fidelity

Moves counts single word steps including framing. Double counts pairs that required both coordinates to move. RMS and max compare to ordinary binary16 merging, in physical units. Peak compares against unrounded target. Error is the norm of the difference from the unrounded target divided by the norm of its applied increment. Ratio divides that error norm by the ordinary rounding error norm. The reported BF16 identity concerns a cast of the ordinary binary16 merge. No model output metric is inferred.

| Code | State | Moves | Double | RMS | Max | Peak | Error | Ratio |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Conjugation | A | 178,552,252 | 0 | 5.2685e-06 | 3.0518e-05 | 0.00018797 | 7.46359% | 3.1065 |
| Conjugation | AB | 178,926,396 | 0 | 5.3116e-06 | 3.0518e-05 | 0.00022363 | 4.99546% | 1.7975 |
| Conjugation | ABC | 179,048,209 | 0 | 5.3556e-06 | 3.0518e-05 | 0.00023167 | 5.13839% | 1.6087 |
| Conjugation | BC | 178,960,701 | 0 | 5.3538e-06 | 3.0518e-05 | 0.00018433 | 6.25661% | 1.6084 |
| Conjugation | C | 178,788,491 | 0 | 5.3813e-06 | 3.0518e-05 | 0.00012107 | 19.44114% | 1.6150 |
| Conjugation | B | 178,845,741 | 0 | 5.3101e-06 | 3.0518e-05 | 0.00013767 | 6.19937% | 1.7973 |
| Conjugation | AC | 178,901,090 | 0 | 5.3836e-06 | 3.0518e-05 | 0.00018286 | 8.22725% | 1.6149 |
| Two scalar bits | A | 211,738,361 | 52,827,759 | 4.6453e-06 | 1.5259e-05 | 0.00018797 | 6.66467% | 2.7740 |
| Two scalar bits | AB | 212,147,624 | 52,971,315 | 4.8162e-06 | 1.5259e-05 | 0.00022363 | 4.62501% | 1.6642 |
| Two scalar bits | ABC | 212,286,387 | 53,023,709 | 4.927e-06 | 1.5259e-05 | 0.00023167 | 4.82035% | 1.5092 |
| Two scalar bits | BC | 212,203,955 | 53,009,496 | 4.9257e-06 | 1.5259e-05 | 0.00018433 | 5.86955% | 1.5089 |
| Two scalar bits | C | 211,933,967 | 52,937,087 | 4.9735e-06 | 1.5259e-05 | 0.00012107 | 18.29986% | 1.5202 |
| Two scalar bits | B | 212,048,615 | 52,944,311 | 4.8153e-06 | 1.5259e-05 | 0.00013767 | 5.74008% | 1.6642 |
| Two scalar bits | AC | 212,067,027 | 52,974,589 | 4.9637e-06 | 1.5259e-05 | 0.00018286 | 7.73320% | 1.5179 |

## Full-array CPU cost

One low-priority CPU thread. Elapsed seconds include all transition checks. The phase arm also counts aliases for the separate ordinary index inside preflight, so these times do not isolate the cost of the coding functions. There are no inference calls. Checkpoint receipt and initial preparation are separate.

| Code | First | Median | p90 | Max | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Conjugation | 47.92 | 114.16 | 162.20 | 179.84 | 1147.92 |
| Two scalar bits | 40.94 | 106.34 | 154.21 | 171.98 | 1087.34 |

| Code | From | To | Initial hash | Read and parse | Preflight | Commit | Verify and release | Total |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Conjugation | base | A | 0.43 | 0.22 | 32.12 | 14.69 | 0.46 | 47.92 |
| Conjugation | A | AB | 0.43 | 4.72 | 54.85 | 37.39 | 0.46 | 97.85 |
| Conjugation | AB | ABC | 0.43 | 4.81 | 79.96 | 62.42 | 0.47 | 148.07 |
| Conjugation | ABC | BC | 0.43 | 4.85 | 95.89 | 78.21 | 0.46 | 179.84 |
| Conjugation | BC | C | 0.43 | 4.85 | 87.08 | 69.37 | 0.46 | 162.20 |
| Conjugation | C | base | 0.43 | 4.86 | 33.39 | 32.89 | 0.46 | 72.04 |
| Conjugation | base | BC | 0.43 | 0.22 | 55.23 | 37.69 | 0.46 | 94.03 |
| Conjugation | BC | B | 0.43 | 4.85 | 75.52 | 58.08 | 0.46 | 139.33 |
| Conjugation | B | AC | 0.43 | 4.80 | 71.12 | 53.64 | 0.47 | 130.47 |
| Conjugation | AC | base | 0.43 | 4.83 | 35.44 | 35.01 | 0.46 | 76.17 |
| Two scalar bits | base | A | 0.43 | 0.22 | 25.35 | 14.48 | 0.47 | 40.94 |
| Two scalar bits | A | AB | 0.43 | 4.17 | 48.05 | 37.14 | 0.47 | 90.25 |
| Two scalar bits | AB | ABC | 0.43 | 4.27 | 72.93 | 61.88 | 0.46 | 139.98 |
| Two scalar bits | ABC | BC | 0.43 | 4.30 | 88.90 | 77.89 | 0.46 | 171.98 |
| Two scalar bits | BC | C | 0.43 | 4.31 | 80.02 | 68.99 | 0.47 | 154.21 |
| Two scalar bits | C | base | 0.43 | 4.29 | 33.58 | 33.15 | 0.47 | 71.92 |
| Two scalar bits | base | BC | 0.43 | 0.22 | 48.31 | 38.31 | 0.47 | 87.74 |
| Two scalar bits | BC | B | 0.44 | 4.38 | 68.74 | 57.75 | 0.47 | 131.77 |
| Two scalar bits | B | AC | 0.43 | 4.25 | 64.09 | 53.18 | 0.47 | 122.42 |
| Two scalar bits | AC | base | 0.43 | 4.31 | 35.68 | 35.25 | 0.47 | 76.13 |

Receipt and conversion took 1158.87 s, preparation took 102.87 s and the full run took 3497.58 s. Peak process RSS was 2,218,295,296 bytes, including arrays, library code, temporary decoded factors and verification space. The excess over the 1,245,708,288 active bytes was 972,587,008 bytes. No unmodified Inkling layers were resident for this measurement.

## Fixed tests

Both paths and every checked digest agreed. The compressed body exceeds one bit per pair = True. The two-bit comparison touched both coordinates in some pairs in every state = True. The phase code had less overall error than the two-bit comparison in 0 of the seven distinct active states. The exact color bound and the body-size comparison have different assumptions. See [the proof](CAPACITY.md).
