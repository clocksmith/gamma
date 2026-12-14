# All paired releases, 16 common directions

The [adapter index](../peft_live/SPECTRA.md) supplies the original release order. Restrict both training and the reach calculation to layers 11, 17 and 23. Give each of the six changes equal weight after normalization to unit Frobenius length. Smaller relative root mean squared errors are better.

## Could an ideal shared program work?

The floor is a lower bound on error even before paying for finite coefficients. Fit uses the common real bases and two unrestricted full cores. Split assigns sixteen independent directions optimally between the two targets. Path is the numerical coefficient error of the earlier two 21,760-byte free-path programs. Last is the error of those programs after installation. Only the first four numbers enter the width comparison. Room requires the floor to be at least 1% below both Split and Path.

| Pair | Floor | Fit | Split | Path | Installed | Room |
|---|---|---|---|---|---|---|
| 1 + 2 | 0.1420838 | 0.1423849 | 0.1423865 | 0.1355858 | 0.1360029 | False |
| 1 + 3 | 0.2941207 | 0.2945435 | 0.2945464 | 0.2957955 | 0.2980425 | False |
| 1 + 4 | 0.3147530 | 0.3151573 | 0.3151598 | 0.3197420 | 0.3209902 | False |
| 1 + 5 | 0.3254513 | 0.3258399 | 0.3258419 | 0.3285034 | 0.3299200 | False |
| 1 + 6 | 0.2059546 | 0.2063338 | 0.2063312 | 0.2051481 | 0.2068593 | False |
| 1 + 7 | 0.3116374 | 0.3120114 | 0.3120153 | 0.3118260 | 0.3121204 | False |
| 1 + 8 | 0.3820972 | 0.3824600 | 0.3824630 | 0.3855007 | 0.3869442 | False |
| 1 + 9 | 0.1381022 | 0.1383909 | 0.1383927 | 0.1380933 | 0.1384044 | False |
| 2 + 3 | 0.3126890 | 0.3131909 | 0.3131928 | 0.3004148 | 0.3026796 | False |
| 2 + 4 | 0.3343147 | 0.3348682 | 0.3348705 | 0.3240201 | 0.3253004 | False |
| 2 + 5 | 0.3448029 | 0.3453217 | 0.3453240 | 0.3326689 | 0.3341149 | False |
| 2 + 6 | 0.2218010 | 0.2222605 | 0.2222654 | 0.2117543 | 0.2134862 | False |
| 2 + 7 | 0.3291740 | 0.3296589 | 0.3296606 | 0.3162112 | 0.3165513 | False |
| 2 + 8 | 0.3970025 | 0.3974805 | 0.3974836 | 0.3890564 | 0.3905271 | False |
| 2 + 9 | 0.1539894 | 0.1543221 | 0.1543245 | 0.1477290 | 0.1481263 | False |
| 3 + 4 | 0.4607054 | 0.4633077 | 0.4676719 | 0.4172535 | 0.4197057 | False |
| 3 + 5 | 0.4715959 | 0.4742594 | 0.4784165 | 0.4240047 | 0.4265740 | False |
| 3 + 6 | 0.3624318 | 0.3631361 | 0.3631408 | 0.3375668 | 0.3404540 | False |
| 3 + 7 | 0.4568902 | 0.4578671 | 0.4578729 | 0.4112189 | 0.4129616 | False |
| 3 + 8 | 0.5116810 | 0.5126704 | 0.5126731 | 0.4695491 | 0.4720635 | False |
| 3 + 9 | 0.3134976 | 0.3141592 | 0.3141583 | 0.3015548 | 0.3037663 | False |
| 4 + 5 | 0.4928377 | 0.4955882 | 0.5003310 | 0.4410442 | 0.4429116 | False |
| 4 + 6 | 0.3849336 | 0.3858352 | 0.3858399 | 0.3587357 | 0.3607136 | False |
| 4 + 7 | 0.4771424 | 0.4781813 | 0.4781843 | 0.4287668 | 0.4298170 | False |
| 4 + 8 | 0.5334225 | 0.5346403 | 0.5346470 | 0.4849910 | 0.4868771 | False |
| 4 + 9 | 0.3361981 | 0.3367291 | 0.3367312 | 0.3250773 | 0.3263117 | False |
| 5 + 6 | 0.3936033 | 0.3943421 | 0.3943472 | 0.3665663 | 0.3686825 | False |
| 5 + 7 | 0.4902242 | 0.4914434 | 0.4914492 | 0.4353395 | 0.4365262 | False |
| 5 + 8 | 0.5404980 | 0.5416901 | 0.5416739 | 0.4908114 | 0.4928101 | False |
| 5 + 9 | 0.3450411 | 0.3456007 | 0.3456027 | 0.3336987 | 0.3350997 | False |
| 6 + 7 | 0.3741636 | 0.3749634 | 0.3749680 | 0.3516985 | 0.3528438 | False |
| 6 + 8 | 0.4414436 | 0.4422440 | 0.4422464 | 0.4184103 | 0.4204823 | False |
| 6 + 9 | 0.2204892 | 0.2209164 | 0.2209218 | 0.2133685 | 0.2150241 | False |
| 7 + 8 | 0.5170566 | 0.5179913 | 0.5179988 | 0.4798092 | 0.4810756 | False |
| 7 + 9 | 0.3252360 | 0.3259963 | 0.3260010 | 0.3172945 | 0.3175905 | False |
| 8 + 9 | 0.4013228 | 0.4018419 | 0.4018155 | 0.3899374 | 0.3913699 | False |

## How many coupled blocks are necessary for these finite targets?

Results are for the fitted core only. Roots are counted with exact arithmetic. The two fits test numerical reconstruction of the rounded cores using the indicated basis change. An unresolved site counts as a miss. The last column counts the sites with a nonreal pair and a successful complex reconstruction.

| Pair | At 11 | At 17 | At 23 | Complex fits / 3 | Real mixer fits / 3 | Coupled fits |
|---|---|---|---|---|---|---|
| 1 + 2 | 5 | 3 | 5 | 3 | 0 | 3 |
| 1 + 3 | 4 | 4 | 4 | 3 | 0 | 3 |
| 1 + 4 | 4 | 5 | 4 | 3 | 0 | 3 |
| 1 + 5 | 5 | 5 | 6 | 3 | 0 | 3 |
| 1 + 6 | 4 | 4 | 3 | 3 | 0 | 3 |
| 1 + 7 | 5 | 4 | 3 | 3 | 0 | 3 |
| 1 + 8 | 4 | 5 | 5 | 3 | 0 | 3 |
| 1 + 9 | 4 | 7 | 5 | 3 | 0 | 3 |
| 2 + 3 | 5 | 5 | 6 | 3 | 0 | 3 |
| 2 + 4 | 5 | 5 | 4 | 3 | 0 | 3 |
| 2 + 5 | 4 | 5 | 4 | 3 | 0 | 3 |
| 2 + 6 | 4 | 6 | 3 | 3 | 0 | 3 |
| 2 + 7 | 4 | 4 | 6 | 3 | 0 | 3 |
| 2 + 8 | 6 | 3 | 6 | 3 | 0 | 3 |
| 2 + 9 | 5 | 4 | 4 | 3 | 0 | 3 |
| 3 + 4 | 5 | 5 | 2 | 3 | 1 | 3 |
| 3 + 5 | 5 | 5 | 5 | 3 | 1 | 3 |
| 3 + 6 | 5 | 4 | 6 | 3 | 0 | 3 |
| 3 + 7 | 6 | 5 | 5 | 3 | 0 | 3 |
| 3 + 8 | 5 | 6 | 4 | 3 | 0 | 3 |
| 3 + 9 | 4 | 5 | 5 | 3 | 0 | 3 |
| 4 + 5 | 4 | 6 | 5 | 3 | 2 | 3 |
| 4 + 6 | 5 | 5 | 6 | 3 | 0 | 3 |
| 4 + 7 | 7 | 5 | 5 | 3 | 0 | 3 |
| 4 + 8 | 5 | 5 | 6 | 3 | 0 | 3 |
| 4 + 9 | 6 | 5 | 4 | 3 | 0 | 3 |
| 5 + 6 | 3 | 5 | 5 | 3 | 0 | 3 |
| 5 + 7 | 4 | 7 | 4 | 3 | 0 | 3 |
| 5 + 8 | 3 | 5 | 5 | 3 | 0 | 3 |
| 5 + 9 | 4 | 5 | 4 | 3 | 0 | 3 |
| 6 + 7 | 4 | 5 | 3 | 3 | 0 | 3 |
| 6 + 8 | 5 | 7 | 5 | 3 | 0 | 3 |
| 6 + 9 | 6 | 5 | 5 | 3 | 0 | 3 |
| 7 + 8 | 4 | 6 | 6 | 3 | 0 | 3 |
| 7 + 9 | 6 | 4 | 5 | 3 | 0 | 3 |
| 8 + 9 | 4 | 5 | 5 | 3 | 0 | 3 |

## Checks and work

| Question | Count |
|---|---|
| Room for the required gain out of 36 | 0 |
| Within 1e-7 of comparison boundary | 0 |
| Simple regular core pairs out of 108 | 108 |
| Pairs with a nonreal root out of 108 | 108 |
| Accurate complex fits out of 108 | 108 |
| Accurate real mixer fits out of 108 | 4 |
| At least two successful sites requiring coupling out of 36 | 36 |

The largest difference between the two energy calculations was 6.439e-15. Numerical acquisition took 193.45 s. The complete fit and all in-memory certificates took 214.33 s including acquisition. Peak RSS was 625,836,032 B. This covers one CPU process. No inference, deployment or blind evaluation was performed.

All polynomials, costs and outcomes appear in the [layer 11](results/11.json), [layer 17](results/17.json) and [layer 23](results/23.json) files. The [proof](PROOF.md) gives the scope of each certificate.
