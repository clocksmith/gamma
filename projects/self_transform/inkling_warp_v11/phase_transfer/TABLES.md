# Routing home-assistant requests with a reversible readout

The locked method **triple** selected 707 of 896 destinations correctly. The 56 intents each contribute 16 requests. The fitting, selection and assessment contributors are disjoint. Counts compare to each method on the same requests. A gain is a correction by the locked method. A loss is a new error. People and intents give wins, ties and losses on the corresponding totals. Adjusted one-sided probabilities cover the seven specified alternatives. People are primary.

| Method | Bytes | Correct | Gains | Losses | People | Holm | Intents | Holm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bare4 | 16,192 | 712 | 24 | 29 | 18 / 174 / 23 | — | 15 / 26 / 15 | — |
| ridge | 516,384 | 711 | 18 | 22 | 12 / 186 / 17 | — | 11 / 32 / 13 | — |
| four | 16,192 | 709 | 21 | 23 | 15 / 183 / 17 | 1 | 11 / 31 / 14 | 1 |
| levels | 16,192 | 709 | 27 | 29 | 18 / 175 / 22 | 1 | 13 / 28 / 15 | 1 |
| e8 | 16,192 | 708 | 24 | 25 | 16 / 182 / 17 | — | 16 / 25 / 15 | — |
| triple | 16,192 | 707 | 0 | 0 | 0 / 215 / 0 | — | 0 / 56 / 0 | — |
| axes | 16,192 | 706 | 23 | 22 | 19 / 176 / 20 | — | 14 / 32 / 10 | — |
| binary | 16,192 | 706 | 33 | 32 | 23 / 170 / 22 | — | 15 / 25 / 16 | — |
| phase | 16,192 | 705 | 29 | 27 | 21 / 175 / 19 | — | 19 / 23 / 14 | — |
| sparse | 16,192 | 705 | 17 | 15 | 13 / 191 / 11 | — | 13 / 33 / 10 | — |
| fixed | 16,192 | 704 | 36 | 33 | 28 / 161 / 26 | 1 | 19 / 22 / 15 | 0.911387 |
| bf_sign | 16,192 | 694 | 41 | 28 | 31 / 162 / 22 | — | 23 / 20 / 13 | — |
| warm56 | 528,704 | 675 | 57 | 25 | 38 / 164 / 13 | — | 29 / 15 / 12 | — |
| square | 16,192 | 660 | 79 | 32 | 52 / 145 / 18 | 0.000116991 | 30 / 17 / 9 | 0.00213004 |
| rr56 | 528,704 | 649 | 79 | 21 | 57 / 144 / 14 | — | 32 / 18 / 6 | — |
| qat13 | 15,508 | 585 | 162 | 40 | 92 / 106 / 17 | 3.06638e-13 | 43 / 5 / 8 | 1.71678e-06 |
| float13 | 122,784 | 577 | 167 | 37 | 97 / 101 / 17 | — | 45 / 3 / 8 | — |
| neighbors | 4,129,280 | 557 | 183 | 33 | 100 / 99 / 16 | — | 47 / 3 / 6 | — |
| warm8 | 75,584 | 548 | 192 | 33 | 107 / 96 / 12 | — | 47 / 5 / 4 | — |
| four13 | 15,508 | 534 | 212 | 39 | 116 / 86 / 13 | 2.33209e-21 | 45 / 4 / 7 | 2.09214e-07 |
| byte6 | 14,272 | 462 | 280 | 35 | 134 / 71 / 10 | 2.59998e-28 | 51 / 1 / 4 | 7.16598e-11 |
| float6 | 56,704 | 460 | 282 | 35 | 135 / 70 / 10 | — | 51 / 1 / 4 | — |
| warm4 | 37,824 | 308 | 421 | 22 | 161 / 53 / 1 | — | 54 / 1 / 1 | — |
| adam56 | 528,704 | 306 | 422 | 21 | 165 / 50 / 0 | — | 55 / 1 / 0 | — |
| rr8 | 75,584 | 55 | 658 | 6 | 194 / 21 / 0 | — | 56 / 0 / 0 | — |
| adam4 | 37,824 | 36 | 677 | 6 | 194 / 21 / 0 | — | 56 / 0 / 0 | — |
| adam8 | 75,584 | 29 | 685 | 7 | 195 / 20 / 0 | — | 56 / 0 / 0 | — |
| rr4 | 37,824 | 22 | 689 | 4 | 195 / 20 / 0 | — | 56 / 0 / 0 | — |
| base | 0 | 16 | 700 | 9 | 197 / 18 / 0 | — | 55 / 0 / 1 | — |

## Criteria specified before assessment

Against the strongest alternative within budget in each resample, the minimum observed accuracy difference was -0.56 percentage points. The lower paired percentile was -2.14 points from 20,000 draws of 215 contributors. The margin is −2 points. This is a bootstrap stability check.

| Criterion | Result |
| --- | --- |
| Trained adapters | pass |
| Other native encodings | fail |
| External readouts | fail |
| Compiled time and argmax agreement | pass |
| Unrestricted probes | pass |
| All required | fail |
| All required and larger timing effect | fail |

## Selection and single-request scoring

Each arm chose from four settings on 224 examples. The training counts refer to 448 examples. Fit time sums all four trials, including any time charged again for a shared fit. Batch and serial times use cached features and the Python driver. A mismatch counts a different single-request top choice from its batch result. Native methods retain no outside payload while active. The sign method keeps a reversal mask. External methods charge the expanded scoring implementation. A dash in the last column means the unrestricted head was not modified or probed in that arm.

| Method | Fit | Selection | Total fit s | Active B | Batch ms | Serial µs | Mismatches | Changes / 16 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bare4 | 448 | 178 | 4.914 | 516,096 | 1.532 | 13.414 | 0 | — |
| ridge | 448 | 176 | 0.031 | 516,320 | 1.031 | 16.691 | 0 | — |
| four | 448 | 175 | 3.603 | 0 | 1.285 | 36.698 | 0 | 0 |
| levels | 448 | 172 | 1.609 | 0 | 1.499 | 38.454 | 0 | 0 |
| e8 | 448 | 176 | 4.402 | 516,096 | 0.866 | 12.112 | 0 | — |
| triple | 448 | 173 | 2.419 | 0 | 1.569 | 39.881 | 0 | 0 |
| axes | 448 | 179 | 1.630 | 516,096 | 1.553 | 13.232 | 0 | — |
| binary | 448 | 176 | 0.055 | 516,096 | 0.875 | 13.648 | 0 | — |
| phase | 448 | 174 | 1.700 | 0 | 1.169 | 36.745 | 0 | 0 |
| sparse | 448 | 177 | 4.939 | 516,096 | 0.711 | 12.651 | 0 | — |
| fixed | 448 | 176 | 1.700 | 0 | 1.227 | 36.822 | 0 | 0 |
| bf_sign | 448 | 167 | 0.044 | 16,192 | 0.768 | 30.815 | 0 | 0 |
| warm56 | 448 | 168 | 0.468 | 528,640 | 1.289 | 21.343 | 0 | — |
| square | 444 | 164 | 1.622 | 0 | 1.782 | 31.497 | 0 | 0 |
| rr56 | 448 | 157 | 0.041 | 528,640 | 1.237 | 21.946 | 0 | — |
| qat13 | 448 | 140 | 0.437 | 122,720 | 1.351 | 19.124 | 0 | — |
| float13 | 448 | 144 | 0.423 | 122,720 | 1.305 | 18.394 | 0 | — |
| neighbors | 388 | 133 | 0.037 | 525,312 | 0.863 | 9.415 | 0 | — |
| warm8 | 448 | 126 | 0.275 | 75,520 | 1.060 | 17.848 | 0 | — |
| four13 | 445 | 134 | 0.422 | 122,720 | 1.367 | 18.647 | 0 | — |
| byte6 | 431 | 118 | 0.258 | 56,640 | 0.941 | 17.477 | 0 | — |
| float6 | 431 | 120 | 0.257 | 56,640 | 0.891 | 17.091 | 0 | — |
| warm4 | 318 | 74 | 0.713 | 37,760 | 0.919 | 17.198 | 0 | — |
| adam56 | 209 | 72 | 0.440 | 528,640 | 2.045 | 23.976 | 0 | — |
| rr8 | 65 | 12 | 0.037 | 75,520 | 1.321 | 17.818 | 0 | — |
| adam4 | 15 | 10 | 0.192 | 37,760 | 0.804 | 17.510 | 0 | — |
| adam8 | 14 | 7 | 0.241 | 75,520 | 1.088 | 18.103 | 0 | — |
| rr4 | 19 | 7 | 0.037 | 37,760 | 0.867 | 16.815 | 0 | — |
| base | — | — | — | 0 | 2.396 | 53.436 | 0 | — |

## Repeated single-thread readout

The first time columns are microseconds per choice on cached features over 13 paired rounds. Native uses ordinary BF16. Inside reads E8 bytes in reserved rows. Outside uses a separate 16,128-byte E8 array. The last column includes an install and a verified recovery when the weights change. The external array was already resident.

| Method | Width | Min | Median | Max | 896 and switch, ms |
| --- | --- | --- | --- | --- | --- |
| inside | 16 | 3.690 | 3.724 | 3.852 | 23.14 |
| native | 16 | 1.754 | 1.823 | 1.913 | 23.90 |
| outside | 16 | 3.663 | 3.784 | 3.880 | 3.39 |

Native was faster in 13/13 rounds. Its median was 0.4894 times the inside median. There were 0 changed choices across all three timing methods.

## Installed and recovered programs

Each method in this table was installed and reversed ten times in the 100 changes. The columns record median and maximum milliseconds including packet reading, validation, mutation and checks. Probe changes are counted against the original choices, including its errors.

| Native method | Install | Max | Undo | Max |
| --- | --- | --- | --- | --- |
| phase | 13.518 | 13.700 | 14.300 | 14.386 |
| fixed | 13.608 | 13.752 | 14.104 | 14.268 |
| square | 7.131 | 7.201 | 14.225 | 14.379 |
| levels | 7.143 | 7.284 | 13.797 | 13.951 |
| triple | 7.101 | 7.166 | 14.927 | 15.105 |

The whole run took 1248.81 seconds on the model clock. Peak process RSS was 21,122,428 KiB. The first head scored 15/16 on the original controls. Feature extraction times include token path assembly. They are shared by all training arms. The second assessment batch series was run with the locked method in memory.

| Split | Repeat | Requests | Feature bytes | Seconds |
| --- | --- | --- | --- | --- |
| fit | no | 448 | 4,128,768 | 221.43 |
| select | no | 224 | 2,064,384 | 109.56 |
| retain | no | 16 | 147,456 | 14.00 |
| assess | no | 896 | 8,257,536 | 421.32 |
| assess | yes | 896 | 8,257,536 | 423.10 |
| retain | yes | 16 | 147,456 | 13.63 |
