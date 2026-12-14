# Routing through the native output rows

Selection chose **triple**. Its development result was **990/1,024**. The 64 intents each have eight fitting, four selection and sixteen development requests. All methods see the same request IDs. None of these outcomes is a blind comparison.

## Changes against each alternative

New and lost count correct answers gained or lost by switching from the named row to the selected program. The last three columns count intents with a positive, zero or negative net change. Bytes are per program, with shared dependencies listed separately. The base uses the original reserved rows.

| Method | Bytes | Correct | New | Lost | Better | Same | Worse |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ridge | 590,144 | 998 | 4 | 12 | 4 | 51 | 9 |
| axes | 18,496 | 996 | 2 | 8 | 1 | 56 | 7 |
| E8 | 18,496 | 994 | 3 | 7 | 3 | 55 | 6 |
| FQ01 | 18,496 | 994 | 2 | 6 | 2 | 57 | 5 |
| phase | 18,496 | 993 | 4 | 7 | 4 | 54 | 6 |
| FQ_raw | 18,496 | 991 | 7 | 8 | 6 | 52 | 6 |
| binary | 18,496 | 991 | 7 | 8 | 5 | 51 | 8 |
| sparse | 18,496 | 991 | 0 | 1 | 0 | 63 | 1 |
| triple | 18,496 | 990 | 0 | 0 | 0 | 64 | 0 |
| BF01 | 18,496 | 983 | 17 | 10 | 9 | 47 | 8 |
| warm64 | 606,272 | 981 | 20 | 11 | 14 | 43 | 7 |
| fixed | 18,496 | 980 | 16 | 6 | 10 | 51 | 3 |
| levels | 18,496 | 979 | 12 | 1 | 9 | 54 | 1 |
| square | 18,496 | 961 | 34 | 5 | 17 | 45 | 2 |
| uncentered_sign | 18,496 | 957 | 41 | 8 | 16 | 44 | 4 |
| rr64 | 606,272 | 949 | 50 | 9 | 27 | 33 | 4 |
| tied2048 | 2,048 | 915 | 82 | 7 | 33 | 30 | 1 |
| warm16 | 151,616 | 910 | 87 | 7 | 33 | 29 | 2 |
| nearest | 4,719,168 | 898 | 97 | 5 | 39 | 24 | 1 |
| adam64 | 606,272 | 896 | 100 | 6 | 38 | 24 | 2 |
| four15 | 17,944 | 873 | 127 | 10 | 37 | 24 | 3 |
| warm8 | 75,840 | 828 | 166 | 4 | 51 | 13 | 0 |
| byte8 | 19,072 | 827 | 166 | 3 | 50 | 14 | 0 |
| tfidf | 23,563 | 756 | 246 | 12 | 52 | 10 | 2 |
| tied512 | 512 | 683 | 313 | 6 | 58 | 5 | 1 |
| adam16 | 151,616 | 670 | 325 | 5 | 59 | 5 | 0 |
| half4 | 19,008 | 593 | 403 | 6 | 63 | 1 | 0 |
| warm4 | 37,952 | 593 | 403 | 6 | 63 | 1 | 0 |
| rr16 | 151,616 | 348 | 642 | 0 | 64 | 0 | 0 |
| adam8 | 75,840 | 323 | 669 | 2 | 62 | 2 | 0 |
| rr8 | 75,840 | 109 | 881 | 0 | 64 | 0 | 0 |
| adam4 | 37,952 | 105 | 886 | 1 | 63 | 1 | 0 |
| rr4 | 37,952 | 31 | 960 | 1 | 64 | 0 | 0 |
| base | 0 | 11 | 979 | 0 | 64 | 0 | 0 |

## Backpropagation and choice

For each row the first number in the objective column is the loss after the inverse-Hessian step. The last two are the losses after each complete discrete sweep. Command changes count accepted block updates and may count the same block twice. Selection uses the first maximum for each family.

| Family | Penalty | Fit / 512 | Select / 256 | Chosen | Objective | Changes | Fit s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| axes | 0.03 | 512 | 247 | yes | 2.88308e+08 → 2.35345e+08 → 2.29386e+08 | 6104 | 0.4394 |
| axes | 0.3 | 511 | 246 |  | 1.86515e+09 → 1.83858e+09 → 1.83207e+09 | 4347 | 0.4343 |
| axes | 3.0 | 510 | 241 |  | 2.88409e+10 → 2.88034e+10 → 2.87926e+10 | 3363 | 0.4358 |
| axes | 30.0 | 495 | 232 |  | 9.15076e+11 → 9.14968e+11 → 9.14947e+11 | 2001 | 0.4352 |
| fixed | 0.03 | 512 | 241 |  | 8.53627e+08 → 5.38968e+08 → 5.14374e+08 | 25301 | 0.4629 |
| fixed | 0.3 | 511 | 242 | yes | 2.9543e+09 → 2.76634e+09 → 2.73722e+09 | 16374 | 0.4494 |
| fixed | 3.0 | 508 | 236 |  | 3.41562e+10 → 3.39866e+10 → 3.39485e+10 | 7917 | 0.4495 |
| fixed | 30.0 | 493 | 227 |  | 9.55863e+11 → 9.55549e+11 → 9.55491e+11 | 3652 | 0.4471 |
| levels | 0.03 | 512 | 244 |  | 7.48662e+08 → 4.23352e+08 → 3.9846e+08 | 30256 | 0.4420 |
| levels | 0.3 | 511 | 246 | yes | 2.78505e+09 → 2.4894e+09 → 2.4509e+09 | 27053 | 0.4397 |
| levels | 3.0 | 506 | 238 |  | 3.23353e+10 → 3.19724e+10 → 3.19133e+10 | 15842 | 0.4385 |
| levels | 30.0 | 488 | 225 |  | 9.33774e+11 → 9.33253e+11 → 9.33211e+11 | 6373 | 0.4363 |
| phase | 0.03 | 512 | 246 | yes | 3.18428e+08 → 2.50037e+08 → 2.43135e+08 | 7601 | 0.4558 |
| phase | 0.3 | 511 | 246 |  | 1.92303e+09 → 1.89034e+09 → 1.88249e+09 | 5320 | 0.4581 |
| phase | 3.0 | 510 | 241 |  | 2.91938e+10 → 2.91501e+10 → 2.91374e+10 | 3774 | 0.4599 |
| phase | 30.0 | 495 | 232 |  | 9.18009e+11 → 9.17888e+11 → 9.17864e+11 | 2193 | 0.4588 |
| sparse | 0.03 | 512 | 246 |  | 2.72228e+08 → 2.23492e+08 → 2.18538e+08 | 3972 | 3.3249 |
| sparse | 0.3 | 511 | 247 | yes | 1.81077e+09 → 1.79303e+09 → 1.78787e+09 | 2819 | 3.2928 |
| sparse | 3.0 | 510 | 241 |  | 2.8507e+10 → 2.84768e+10 → 2.84678e+10 | 2293 | 3.3201 |
| sparse | 30.0 | 497 | 231 |  | 9.12322e+11 → 9.12223e+11 → 9.12202e+11 | 1534 | 3.2870 |
| square | 0.03 | 511 | 236 |  | 1.73991e+09 → 1.06623e+09 → 1.02221e+09 | 53740 | 0.4367 |
| square | 0.3 | 511 | 237 | yes | 4.54307e+09 → 4.08053e+09 → 4.03213e+09 | 37831 | 0.4395 |
| square | 3.0 | 502 | 226 |  | 4.00562e+10 → 3.96676e+10 → 3.96064e+10 | 19646 | 0.4414 |
| square | 30.0 | 483 | 213 |  | 9.94672e+11 → 9.94169e+11 → 9.94078e+11 | 8212 | 0.4364 |
| triple | 0.03 | 512 | 246 |  | 2.75442e+08 → 2.24472e+08 → 2.19567e+08 | 4154 | 0.6837 |
| triple | 0.3 | 511 | 247 | yes | 1.81778e+09 → 1.79806e+09 → 1.79209e+09 | 2954 | 0.6925 |
| triple | 3.0 | 510 | 241 |  | 2.85382e+10 → 2.85075e+10 → 2.84979e+10 | 2334 | 0.7019 |
| triple | 30.0 | 497 | 230 |  | 9.12599e+11 → 9.12502e+11 → 9.12479e+11 | 1548 | 0.6779 |

## Serving and restoration

Installation and restoration use the ordinary BF16 head. Each family has ten round trips in the 100-transition stress test. Timing gives milliseconds per one-way change, including loading, preflight, write and verification. The final columns time scoring 1,024 cached features in one batch or in sequence and exclude the common backbone. Head time on cached features cannot determine full request latency.

| Method | Median | p90 | Max | Batch ms | µs per item | Single vs batch flips | Unrestricted changes / 16 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| phase | 16.1552 | 16.5356 | 16.6040 | 1.2981 | 36.6949 | 0 | 0 |
| fixed | 16.0132 | 16.3867 | 16.4333 | 1.8730 | 38.1467 | 0 | 0 |
| square | 12.3667 | 16.5149 | 16.5769 | 1.5166 | 34.5382 | 0 | 0 |
| levels | 11.9975 | 15.9478 | 16.0053 | 1.5510 | 38.0636 | 0 | 0 |
| triple | 12.6829 | 17.3370 | 17.4304 | 1.5922 | 49.7441 | 0 | 0 |
| axes | — | — | — | 1.4430 | 12.7945 | 0 | — |
| sparse | — | — | — | 0.7534 | 12.5869 | 0 | — |

| Component of 100 changes | Median ms | p90 ms | Max ms |
| --- | --- | --- | --- |
| preflight | 7.9006 | 8.3036 | 8.7056 |
| commit | 7.6945 | 8.1375 | 8.5674 |
| check | 0.1317 | 0.1359 | 0.1374 |
| total | 15.7224 | 16.5747 | 17.4067 |
| with_load | 15.7690 | 16.6040 | 17.4304 |

The phase selection table took 1,176 packed bytes, the expanded prefixes 60,932 bytes and the permutation and signs 6,144 bytes. The fitting state array used 294,912 bytes. Peak process RSS was 21,024,032 KiB. The joint fitting and selection stage took 24.897 seconds. The model trial took 1638.361 seconds on its logged clock.

Dropping the tiny stored coordinates of Triple for a separate sparse score changed 0 decisions. The largest absolute logit difference was 1.192093e-07. Keeping the full decoded rows externally gave the same logit bytes for every native arm.

| Criterion | Pass |
| --- | --- |
| gap | yes |
| native | yes |
| neighborhood | yes |
| retention | yes |
| smaller_4bit | yes |
| Qualifies for a separate test | yes |
