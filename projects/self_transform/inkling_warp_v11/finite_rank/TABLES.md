# Does saturation hide correct winners?

Every column below concerns the 512 fitting inputs. Both programs start from the 64 archived BF16 rows converted to FP32. The third component adds one scalar to all contender scores, with a different value for each input. In real arithmetic all pairwise gaps before the cap agree. That need not hold with rounded factors.

Range of the widest original row 71.208. The locked rule fixed the score gap coefficient at 256. The unchanged base fitted 4/512.

| Factors | Bytes | Raw strict | Raw winners | Capped strict | Capped winners | Top ties | Losses on target ties |
|---|---:|---:|---:|---:|---:|---:|---:|
| single2 | 18,944 | 512 | 512 | 24 | 32 | 488 | 480 |
| single3 | 28,416 | 512 | 512 | 512 | 512 | 0 | 0 |
| half2 | 9,472 | 512 | 512 | 24 | 32 | 488 | 480 |
| half3 | 14,208 | 512 | 512 | 512 | 512 | 0 | 0 |

Raw gaps are the target score minus the highest other score. The next table compares every raw gap against the ideal squared-distance gap and checks the arithmetic using a second matrix product. Norms are Frobenius norms of the complete change to the original 64 rows. Error columns use the maximum absolute error. The double calculation uses the stored factors with the reference FP32 base scores.

| Factors | Norm | Smallest gap | Capped min. gap | Gap error | FP32 vs double | Capped vs double |
|---|---:|---:|---:|---:|---:|---:|
| single2 | 3.172e+05 | 229.16 | 0 | 0.63125 | 0.33438 | 2.2264e-06 |
| single3 | 3.4782e+05 | 229.16 | 26.154 | 0.6491 | 0.38164 | 2.0817e-06 |
| half2 | 3.1719e+05 | 230.52 | 0 | 232.69 | 0.36469 | 2.1904e-06 |
| half3 | 3.4781e+05 | 230.52 | 0.060028 | 232.67 | 0.42778 | 1.9929e-06 |

Here single and half refer to FP32 and FP16 storage. Both multiply in FP32. Exact equality at the largest score counts as a top tie, including ties between two wrong classes. The lowest index wins. Payload sizes count only the floating-point factors, without a file envelope. The rank-two files are prefixes of the rank-three files.

* Two FP32 components give strict raw winners — pass.
* The cap loses a target on a tie — pass.
* Three FP32 components give strict raw and capped winners — pass.

All fits, matrix products and score-file writes inside the interpolation function took 0.0684 s on one CPU thread. Peak process memory was 543.05 MiB. This excludes full-model feature extraction. Training labels were supplied to the linear system. Even a positive outcome demonstrates interpolation only.
