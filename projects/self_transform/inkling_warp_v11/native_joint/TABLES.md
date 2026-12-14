# Two numerical inputs recovered from one ordinary-sized array

[Release](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee). We compared 120 sites and 622,854,144 binary16 weights. The starting model projections occupy 1,245,708,288 bytes. The original rank-32 BF16 A and B arrays occupy 34,996,224 bytes. These sizes exclude the rest of Inkling. Every successful return matches both inputs byte for byte. Every accepted active projection matches the BF16 cast of the ordinary binary16 merge. Source, initial, adapter and reference digests match the [rank-coordinate ledger](../native_gauge/measured/projections.json).

## Finite search on generated planes

Mean squared perturbation divided by that of direct assignment, averaged over eight generated patterns in each split. Earliest winning index among 96 candidates, zero based. Each coefficient table takes 32 shared bytes. No change after this search.

| Encoder | Training | Diagnostic | Index | Fit (s) |
| --- | ---: | ---: | ---: | ---: |
| binary16 | 0.745226 | 0.737375 | 95 | 0.37 |
| binary64 | 0.690774 | 0.687900 | 57 | 0.88 |
| phase16 | 0.725341 | 0.728210 | 60 | 0.55 |

## Error relative to the unrounded published change

Each cell is a ratio of Frobenius norms after pooling 24 matrices. The numerator is the distance from the active array to start plus unrounded LoRA. The denominator is the norm of that LoRA. Ordinary rounds once. Dashes mean at least one site was rejected.

| Layer family | Ordinary | direct | binary16 | phase16 | binary64 |
| --- | ---: | ---: | ---: | ---: | ---: |
| k_proj.linear | 14.0195% | 17.3190% | 16.8569% | 16.7276% | 16.6537% |
| o_proj.gate_proj | 12.7924% | 13.3002% | 13.2225% | 13.2199% | 13.1897% |
| o_proj.linear | 10.1201% | 10.4806% | 10.4323% | 10.4175% | 10.4017% |
| q_proj.linear | 13.3770% | 13.9220% | 13.8314% | 13.8264% | 13.7964% |
| v_proj.linear | 10.8057% | 13.1263% | 12.9133% | 12.7906% | 12.7387% |

Each ratio below divides that error by the ordinary error. The limit is 1.25 per family. Worst gives the largest ratio at any single matrix, with its zero-based site number. The last column gives the largest single-row squared change from ordinary in units of 2⁻⁴⁸. Active changes count weight words, including all headers.

| Family | Method | Ratio | Worst | Site | Changes | Row peak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| k_proj.linear | direct | 1.23536 | 1.25067 | 15 | 14,398,552 | 31,735,054 |
| k_proj.linear | binary16 | 1.20239 | 1.20783 | 15 | 12,189,942 | 10,214,371 |
| k_proj.linear | phase16 | 1.19317 | 1.19977 | 15 | 12,269,612 | 9,624,934 |
| k_proj.linear | binary64 | 1.18790 | 1.19387 | 15 | 11,870,338 | 9,858,999 |
| o_proj.gate_proj | direct | 1.03969 | 1.04301 | 1 | 23,498,508 | 6,012,591 |
| o_proj.gate_proj | binary16 | 1.03362 | 1.03496 | 1 | 19,254,197 | 1,340,105 |
| o_proj.gate_proj | phase16 | 1.03342 | 1.03422 | 1 | 19,438,395 | 1,329,055 |
| o_proj.gate_proj | binary64 | 1.03106 | 1.03218 | 1 | 18,853,930 | 1,213,452 |
| o_proj.linear | direct | 1.03563 | 1.03703 | 32 | 23,285,537 | 1,913,491 |
| o_proj.linear | binary16 | 1.03085 | 1.03332 | 32 | 19,459,029 | 1,376,363 |
| o_proj.linear | phase16 | 1.02939 | 1.03164 | 32 | 19,531,513 | 1,334,258 |
| o_proj.linear | binary64 | 1.02783 | 1.02986 | 32 | 19,065,798 | 1,336,728 |
| q_proj.linear | direct | 1.04074 | 1.04382 | 3 | 23,504,906 | 5,969,628 |
| q_proj.linear | binary16 | 1.03397 | 1.03513 | 3 | 19,245,281 | 1,354,193 |
| q_proj.linear | phase16 | 1.03360 | 1.03451 | 23 | 19,428,273 | 1,366,211 |
| q_proj.linear | binary64 | 1.03135 | 1.03244 | 3 | 18,836,009 | 1,345,618 |
| v_proj.linear | direct | 1.21476 | 1.23856 | 4 | 14,342,209 | 31,317,653 |
| v_proj.linear | binary16 | 1.19504 | 1.20379 | 69 | 12,235,703 | 9,530,277 |
| v_proj.linear | phase16 | 1.18369 | 1.19406 | 4 | 12,325,957 | 13,551,126 |
| v_proj.linear | binary64 | 1.17889 | 1.18951 | 4 | 11,920,157 | 8,820,946 |

## Does using complex planes account for the precision?

Reduction of squared distance from ordinary rounding by phase16. Positive favors the complex encoding. The separate test for distinctive credit requires at least 5% against each of these alternatives, as well as all phase16 recovery and accuracy checks.

| Family | Direct | Binary with 16 states | Binary with 64 states |
| --- | ---: | ---: | ---: |
| k_proj.linear | +19.471% | +5.000% | -2.997% |
| o_proj.gate_proj | +16.063% | +0.599% | -7.752% |
| o_proj.linear | +17.757% | +4.808% | -5.673% |
| q_proj.linear | +17.811% | +1.119% | -7.235% |
| v_proj.linear | +15.627% | +6.333% | -2.906% |

## Storage

For the 120 sites with at least one installation, all encoders used the same 24,293,196 compressed adapter bytes, 22,691 inverse bytes (167,856 bits before padding), and 440,832 framing bytes within the projection arrays. The body had 562,376,208 usable bits in total. The raw factor data without DEFLATE would fit at 120 of these sites. An ordinary exact merge with an external program can keep the compressed factor arrays and the smaller 430-byte [pooled inverse index](../native_gauge/README.md) or obtain the original factors on demand. Both avoid all of the reported changes from ordinary. The new decoder does not fetch the factors again.

The last two columns are the fewest free body bits in any strip after encoding with or without factor compression.

| Family | Sites | Factor bytes | Index bytes | Headers | Free | Free if raw |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| k_proj.linear | 24 | 3,554,235 | 1,867 | 43,008 | 55,558 | 22,870 |
| o_proj.gate_proj | 24 | 5,740,890 | 5,828 | 129,024 | 90,432 | 72,864 |
| o_proj.linear | 24 | 5,717,026 | 7,050 | 96,768 | 120,506 | 96,602 |
| q_proj.linear | 24 | 5,740,389 | 5,693 | 129,024 | 89,594 | 71,826 |
| v_proj.linear | 24 | 3,540,656 | 2,253 | 43,008 | 56,046 | 22,854 |

## Sequential CPU cost

Milliseconds per projection. The first observation is the first site for that method. Export includes IPC with a separate decoder process, full factor export, checks and restoring the projection. The last line includes both installation and export plus garbage collection. Totals are seconds across the installed matrices. These are single runs over matrices of different sizes.

| Encoder | Stage | First | Median | p90 | Maximum | Total (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| binary16 | Install | 475.15 | 1255.82 | 1297.02 | 1337.98 | 115.02 |
| binary16 | Reader only | 306.24 | 889.90 | 909.98 | 937.17 | 79.67 |
| binary16 | Export | 306.51 | 890.24 | 910.31 | 937.52 | 79.71 |
| binary16 | Both | 800.69 | 2168.47 | 2229.66 | 2294.85 | 197.30 |
| binary64 | Install | 710.28 | 1852.77 | 1901.30 | 1942.60 | 168.51 |
| binary64 | Reader only | 310.99 | 890.64 | 909.30 | 927.09 | 79.61 |
| binary64 | Export | 311.29 | 890.98 | 909.63 | 927.42 | 79.64 |
| binary64 | Both | 1041.61 | 2764.92 | 2829.58 | 2895.17 | 250.73 |
| direct | Install | 303.48 | 808.06 | 815.77 | 831.00 | 73.29 |
| direct | Reader only | 269.48 | 799.21 | 810.06 | 836.33 | 71.07 |
| direct | Export | 269.81 | 799.56 | 810.39 | 836.66 | 71.11 |
| direct | Both | 593.59 | 1630.97 | 1649.45 | 1675.18 | 146.97 |
| phase16 | Install | 532.57 | 1447.32 | 1490.42 | 1527.02 | 131.54 |
| phase16 | Reader only | 313.72 | 913.77 | 932.83 | 954.94 | 81.73 |
| phase16 | Export | 313.99 | 914.11 | 933.16 | 955.27 | 81.76 |
| phase16 | Both | 865.94 | 2386.35 | 2442.60 | 2506.65 | 215.88 |

Elapsed 1781.13 s. Time receiving and converting model arrays was 903.72 s, reading public factors 20.40 s, and auditing references 45.54 s. The sum of writer and reader high-water memory was 441,417,728 bytes, double counting the shared array. Writer alone peaked at 376,258,560 bytes. Data were processed one projection at a time. No transformer call was timed.

| Method | Returned | Failures | Qualified |
| --- | ---: | ---: | ---: |
| binary16 | 120 | 0 | True |
| binary64 | 120 | 0 | True |
| direct | 120 | 0 | True |
| phase16 | 120 | 0 | True |

The prospective tests returned binary16 = False, binary64 = False, direct = True, distinct = False, joint = True.
