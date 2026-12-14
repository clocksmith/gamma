# Serving 64 destinations on Inkling 2 Mini

Scores come from 1,024 CLINC150 development requests in 64 equally sized classes. Each arm uses the same allowed destination IDs, and all Inkling arms use the same unchanged upstream model. The two runs reproduced the packed hidden states and the complete starting head digest. Every selected model was locked before computing assessment features. The training split supplied 512 fit and 256 selection examples.

| Candidate | Smallest margin against the eight controls | Largest adjusted p | Quality | Retention |
|---|---:|---:|---|---|
| BF01 | +15.14 pp | 9.0594e-14 | pass | pass |
| FQ01 | +16.21 pp | 1.7764e-15 | pass | pass |

## All 27 arms

Each setting was chosen by training-source selection count alone. Columns give correct requests at the three stages. Readout time averages 1,024 separate calls on cached features. It omits the transformer. Probe changes count unrestricted next-token winners against the original head on 16 unrelated prompts. A dash means unmeasured or inapplicable.

| Arm | Fit | Select | Assess | Accuracy | Packet B | Fit s | Readout µs | Changed probes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BF01 | 512 | 243 | 983 | 96.00% | 18,496 | 0.0464 | 38.23 | 0 |
| E8 | 512 | 247 | 994 | 97.07% | 18,496 | 1.3125 | 23.73 | – |
| FQ01 | 512 | 247 | 994 | 97.07% | 18,496 | 1.3100 | 36.20 | 0 |
| FQ_raw | 512 | 247 | 991 | 96.78% | 18,496 | 1.3125 | 35.85 | 1 |
| adam16 | 403 | 174 | 670 | 65.43% | 151,616 | 0.2885 | 17.52 | 0 |
| adam4 | 69 | 22 | 105 | 10.25% | 37,952 | 0.2237 | 16.34 | 3 |
| adam64 | 512 | 227 | 896 | 87.50% | 606,272 | 0.4984 | 22.73 | 0 |
| adam8 | 194 | 75 | 323 | 31.54% | 75,840 | 0.2675 | 16.63 | 0 |
| base | – | – | 11 | 1.07% | 0 | – | 37.36 | 0 |
| binary | 512 | 247 | 991 | 96.78% | 18,496 | 0.0440 | 8.73 | – |
| byte8 | 512 | 214 | 827 | 80.76% | 19,072 | 0.3438 | 26.16 | 0 |
| four15 | 512 | 220 | 873 | 85.25% | 17,944 | 0.5500 | 17.73 | 0 |
| half4 | 459 | 147 | 593 | 57.91% | 19,008 | 0.7805 | 25.51 | 0 |
| nearest | 512 | 240 | 898 | 87.70% | 4,719,168 | 0.0340 | 66.42 | – |
| ridge | 512 | 247 | 998 | 97.46% | 590,144 | 0.0325 | 12.49 | – |
| rr16 | 285 | 85 | 348 | 33.98% | 151,616 | 0.0450 | 17.31 | 0 |
| rr4 | 16 | 5 | 31 | 3.03% | 37,952 | 0.0446 | 16.19 | 0 |
| rr64 | 512 | 235 | 949 | 92.68% | 606,272 | 0.0483 | 22.56 | 0 |
| rr8 | 67 | 26 | 109 | 10.64% | 75,840 | 0.0447 | 16.59 | 0 |
| tfidf | 512 | 195 | 756 | 73.83% | 23,563 | 1.5061 | 360.07 | – |
| tied2048 | 507 | 228 | 915 | 89.36% | 2,048 | 0.0365 | 37.93 | 0 |
| tied512 | 434 | 173 | 683 | 66.70% | 512 | 0.0331 | 38.12 | 0 |
| uncentered_sign | 511 | 238 | 957 | 93.46% | 18,496 | 0.0312 | 31.28 | 0 |
| warm16 | 512 | 230 | 910 | 88.87% | 151,616 | 0.3289 | 17.33 | 0 |
| warm4 | 459 | 147 | 593 | 57.91% | 37,952 | 0.7813 | 16.45 | 0 |
| warm64 | 512 | 243 | 981 | 95.80% | 606,272 | 0.5318 | 22.54 | 0 |
| warm8 | 512 | 214 | 828 | 80.86% | 75,840 | 0.3434 | 16.58 | 0 |

FQ_raw uses the code selected for E8, which explains their common selection figures. FQ_raw deploys that code with the original folded weights. E8 performs external classification. The measured in-place FQ01 scores were also reproduced by decoding its packet outside the head. Thus even a gain against LoRA cannot establish a benefit from writing the result in place.

## BF01 minus each alternative

The adjusted probabilities use one Holm family of 16 one-sided sign tests across classes. The other rows are descriptive. Ties are excluded from each test.

| Comparator | Net pp | Corrected | Newly wrong | Classes won / tied / lost | Adjusted p |
|---|---:|---:|---:|---:|---:|
| E8 | -1.07 | 7 | 18 | 4 / 51 / 9 | – |
| FQ01 | -1.07 | 9 | 20 | 5 / 50 / 9 | – |
| FQ_raw | -0.78 | 9 | 17 | 5 / 52 / 7 | – |
| adam16 | +30.57 | 320 | 7 | 57 / 6 / 1 | – |
| adam4 | +85.74 | 880 | 2 | 62 / 2 / 0 | 2.385e-18 |
| adam64 | +8.50 | 100 | 13 | 39 / 21 / 4 | – |
| adam8 | +64.45 | 664 | 4 | 62 / 2 / 0 | 2.385e-18 |
| base | +94.92 | 972 | 0 | 64 / 0 / 0 | – |
| binary | -0.78 | 5 | 13 | 2 / 56 / 6 | – |
| byte8 | +15.23 | 161 | 5 | 49 / 14 / 1 | 9.059e-14 |
| four15 | +10.74 | 127 | 17 | 36 / 24 / 4 | – |
| half4 | +38.09 | 396 | 6 | 62 / 2 / 0 | 2.385e-18 |
| nearest | +8.30 | 94 | 9 | 40 / 23 / 1 | – |
| ridge | -1.46 | 5 | 20 | 3 / 51 / 10 | – |
| rr16 | +62.01 | 636 | 1 | 63 / 1 / 0 | – |
| rr4 | +92.97 | 953 | 1 | 64 / 0 / 0 | 8.674e-19 |
| rr64 | +3.32 | 43 | 9 | 24 / 38 / 2 | – |
| rr8 | +85.35 | 875 | 1 | 64 / 0 / 0 | 8.674e-19 |
| tfidf | +22.17 | 245 | 18 | 52 / 10 / 2 | – |
| tied2048 | +6.64 | 83 | 15 | 34 / 26 / 4 | – |
| tied512 | +29.30 | 309 | 9 | 58 / 5 / 1 | – |
| uncentered_sign | +2.54 | 37 | 11 | 15 / 43 / 6 | – |
| warm16 | +7.13 | 90 | 17 | 35 / 25 / 4 | – |
| warm4 | +38.09 | 396 | 6 | 62 / 2 / 0 | 2.385e-18 |
| warm64 | +0.20 | 18 | 16 | 11 / 47 / 6 | – |
| warm8 | +15.14 | 160 | 5 | 49 / 14 / 1 | 9.059e-14 |

## FQ01 minus each alternative

The adjusted probabilities use one Holm family of 16 one-sided sign tests across classes. The other rows are descriptive. Ties are excluded from each test.

| Comparator | Net pp | Corrected | Newly wrong | Classes won / tied / lost | Adjusted p |
|---|---:|---:|---:|---:|---:|
| BF01 | +1.07 | 20 | 9 | 9 / 50 / 5 | – |
| E8 | +0.00 | 3 | 3 | 2 / 59 / 3 | – |
| FQ_raw | +0.29 | 7 | 4 | 6 / 54 / 4 | – |
| adam16 | +31.64 | 329 | 5 | 58 / 6 / 0 | – |
| adam4 | +86.82 | 890 | 1 | 63 / 1 / 0 | 1.301e-18 |
| adam64 | +9.57 | 101 | 3 | 38 / 26 / 0 | – |
| adam8 | +65.53 | 673 | 2 | 62 / 2 / 0 | 2.385e-18 |
| base | +96.00 | 983 | 0 | 64 / 0 / 0 | – |
| binary | +0.29 | 8 | 5 | 5 / 55 / 4 | – |
| byte8 | +16.31 | 169 | 2 | 51 / 13 / 0 | 1.776e-15 |
| four15 | +11.82 | 127 | 6 | 38 / 25 / 1 | – |
| half4 | +39.16 | 407 | 6 | 62 / 2 / 0 | 2.385e-18 |
| nearest | +9.38 | 100 | 4 | 39 / 24 / 1 | – |
| ridge | -0.39 | 3 | 7 | 3 / 56 / 5 | – |
| rr16 | +63.09 | 646 | 0 | 63 / 1 / 0 | – |
| rr4 | +94.04 | 964 | 1 | 64 / 0 / 0 | 8.674e-19 |
| rr64 | +4.39 | 50 | 5 | 26 / 38 / 0 | – |
| rr8 | +86.43 | 885 | 0 | 64 / 0 / 0 | 8.674e-19 |
| tfidf | +23.24 | 249 | 11 | 52 / 10 / 2 | – |
| tied2048 | +7.71 | 85 | 6 | 34 / 27 / 3 | – |
| tied512 | +30.37 | 316 | 5 | 58 / 5 / 1 | – |
| uncentered_sign | +3.61 | 44 | 7 | 16 / 45 / 3 | – |
| warm16 | +8.20 | 90 | 6 | 35 / 27 / 2 | – |
| warm4 | +39.16 | 407 | 6 | 62 / 2 / 0 | 2.385e-18 |
| warm64 | +1.27 | 18 | 5 | 14 / 46 / 4 | – |
| warm8 | +16.21 | 169 | 3 | 51 / 13 / 0 | 1.776e-15 |

## Resource checks

FQ01 feature extraction used 437.75 s for fitting and selection and 578.54 s on assessment. Fresh assessment with the program installed used 582.37 s. Process peak was 20.05 GiB for the combined run. Full elapsed time was 1642.91 s. The two processes matched 29 batch hashes before replay. See [BF01 accounting](../bithead/TABLES.md) for the other process.

| FQ01 transition component | Median ms | p90 ms | Max ms |
|---|---:|---:|---:|
| preflight | 0.9938 | 1.0707 | 1.1021 |
| write | 0.7426 | 0.8197 | 0.9144 |
| verification | 0.1261 | 0.1276 | 0.1328 |
| total | 1.8627 | 2.0164 | 2.1095 |

100/100 transitions finished below 20 ms. The two programs alternated on the same 64 rows. Checks cover those 294,912 bytes during the run, with a full head hash before and after. This is a CPU implementation with tagged integer rows. It does not time changes to recurrent Q16 projection matrices.

| Added arm | Extra decoded weights B | Setup ms | Batch ms | Serial decisions changed |
|---|---:|---:|---:|---:|
| FQ01 | 0 | 2.167 | 0.836 | 0 |
| FQ_raw | 0 | 2.072 | 1.563 | 0 |
| E8 | 147,456 | 0.201 | 0.762 | 0 |

Setup here covers install with verification or external code expansion. The shared E8 alphabet includes the zero vector. Numeric workspace includes selected rows, a 589,824-byte FP32 scoring view, reductions, activations and the optimizer. Neither variant requires a saved clean matrix for its inverse.
