# One 64-way classification decision per request

Development data from CLINC150. The 64 desk codes are arbitrary. The unadapted model lacks these assignments. All trained methods have 512 fit and 256 selection cases. Assessment uses the same 1,024 separate public validation requests for every arm. The first maximum over four selection settings wins. These are predictions from an allowed set of one-token codes.

## Decisions and costs

Settings are zero-based. The combined fitting times include all settings for one arm. Reused work is charged to each arm. Single scoring times measure only the readout per request, including Python and dispatch overhead. A dash indicates inapplicable or unmeasured costs. Probes compare unrestricted next-token winners against the base.

| Arm | Setting | Fit /512 | Selection /256 | Assess /1,024 | Program B | Fit s | Scoring µs | Changed probes /16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| base | – | – | – | 11 | 0 | – | 37.36 | 0 |
| BF01 | 0 | 512 | 243 | 983 | 18,496 | 0.0464 | 38.23 | 0 |
| tied512 | 3 | 434 | 173 | 683 | 512 | 0.0331 | 38.12 | 0 |
| tied2048 | 2 | 507 | 228 | 915 | 2,048 | 0.0365 | 37.93 | 0 |
| uncentered_sign | 1 | 511 | 238 | 957 | 18,496 | 0.0312 | 31.28 | 0 |
| binary | 0 | 512 | 247 | 991 | 18,496 | 0.0440 | 8.73 | – |
| ridge | 0 | 512 | 247 | 998 | 590,144 | 0.0325 | 12.49 | – |
| nearest | 2 | 512 | 240 | 898 | 4,719,168 | 0.0340 | 66.42 | – |
| tfidf | 2 | 512 | 195 | 756 | 23,563 | 1.5061 | 360.07 | – |
| adam4 | 3 | 69 | 22 | 105 | 37,952 | 0.2237 | 16.34 | 3 |
| warm4 | 3 | 459 | 147 | 593 | 37,952 | 0.7813 | 16.45 | 0 |
| rr4 | 0 | 16 | 5 | 31 | 37,952 | 0.0446 | 16.19 | 0 |
| adam8 | 2 | 194 | 75 | 323 | 75,840 | 0.2675 | 16.63 | 0 |
| warm8 | 3 | 512 | 214 | 828 | 75,840 | 0.3434 | 16.58 | 0 |
| rr8 | 0 | 67 | 26 | 109 | 75,840 | 0.0447 | 16.59 | 0 |
| adam16 | 2 | 403 | 174 | 670 | 151,616 | 0.2885 | 17.52 | 0 |
| warm16 | 3 | 512 | 230 | 910 | 151,616 | 0.3289 | 17.33 | 0 |
| rr16 | 0 | 285 | 85 | 348 | 151,616 | 0.0450 | 17.31 | 0 |
| adam64 | 2 | 512 | 227 | 896 | 606,272 | 0.4984 | 22.73 | 0 |
| warm64 | 0 | 512 | 243 | 981 | 606,272 | 0.5318 | 22.54 | 0 |
| rr64 | 0 | 512 | 235 | 949 | 606,272 | 0.0483 | 22.56 | 0 |
| half4 | 3 | 459 | 147 | 593 | 19,008 | 0.7805 | 25.51 | 0 |
| byte8 | 3 | 512 | 214 | 827 | 19,072 | 0.3438 | 26.16 | 0 |
| four15 | 3 | 512 | 220 | 873 | 17,944 | 0.5500 | 17.73 | 0 |

## BF01 relative to each alternative

Gains and losses are individual requests. The one-sided test counts how many of the 64 classes improved versus worsened. The adjusted column uses the first eight-comparison family. All other comparisons are descriptive. The separate [joint check](../route/PLAN.md) uses a wider family and controls which program, if any, qualifies for transfer.

| Compared with | Gained | Lost | Net pp | Classes won / tied / lost | Adjusted p |
|---|---:|---:|---:|---:|---:|
| adam16 | 320 | 7 | +30.57 | 57 / 6 / 1 | – |
| adam4 | 880 | 2 | +85.74 | 62 / 2 / 0 | 1.301e-18 |
| adam64 | 100 | 13 | +8.50 | 39 / 21 / 4 | – |
| adam8 | 664 | 4 | +64.45 | 62 / 2 / 0 | 1.301e-18 |
| base | 972 | 0 | +94.92 | 64 / 0 / 0 | – |
| binary | 5 | 13 | -0.78 | 2 / 56 / 6 | – |
| byte8 | 161 | 5 | +15.23 | 49 / 14 / 1 | 9.059e-14 |
| four15 | 127 | 17 | +10.74 | 36 / 24 / 4 | – |
| half4 | 396 | 6 | +38.09 | 62 / 2 / 0 | 1.301e-18 |
| nearest | 94 | 9 | +8.30 | 40 / 23 / 1 | – |
| ridge | 5 | 20 | -1.46 | 3 / 51 / 10 | – |
| rr16 | 636 | 1 | +62.01 | 63 / 1 / 0 | – |
| rr4 | 953 | 1 | +92.97 | 64 / 0 / 0 | 4.337e-19 |
| rr64 | 43 | 9 | +3.32 | 24 / 38 / 2 | – |
| rr8 | 875 | 1 | +85.35 | 64 / 0 / 0 | 4.337e-19 |
| tfidf | 245 | 18 | +22.17 | 52 / 10 / 2 | – |
| tied2048 | 83 | 15 | +6.64 | 34 / 26 / 4 | – |
| tied512 | 309 | 9 | +29.30 | 58 / 5 / 1 | – |
| uncentered_sign | 37 | 11 | +2.54 | 15 / 43 / 6 | – |
| warm16 | 90 | 17 | +7.13 | 35 / 25 / 4 | – |
| warm4 | 396 | 6 | +38.09 | 62 / 2 / 0 | 1.301e-18 |
| warm64 | 18 | 16 | +0.20 | 11 / 47 / 6 | – |
| warm8 | 160 | 5 | +15.14 | 49 / 14 / 1 | 9.059e-14 |

Quality criterion on all eight comparisons **passed**. BF01 retention criterion **passed**. The complete head and all checked scores returned exactly after the inverse.

## Lifecycle

Model loading took 19.586 s. The common fit and selection forward took 450.212 s. The assessment forward took 589.758 s, or 575.94 ms per request in packed batches. The fresh pass with BF01 installed, including scoring, took 586.623 s. The model-free TF-IDF control does not require these hidden states. This experiment cannot show single-request end-to-end latency.

Process peak 20.11 GiB. Total run 1692.28 s, including shared fitting and checks. The score cache holds 16,515,072 bytes of FP32 hidden states if all three parts coexist. We release the training states before assessment. The model already contains the output matrix. Selected rows occupy 294,912 bytes. Each FP32 selection view takes 589,824 bytes. BF01 forms this view per call, while resident LoRA uses one for the evaluation interval. Repeating the view creation is charged to the BF01 readout. For low-rank arms add decoded FP32 factors when resident, including for packed variants. Costs below exclude the common model, runtime, Python containers and allocator slack.

| Arm | Packet B | Decoded task tensor B | Prepare ms | Batch ms | Serial vs batch changes |
|---|---:|---:|---:|---:|---:|
| base | 0 | 0 | 0.003 | 1.498 | 0 |
| BF01 | 18,496 | 0 | 1.120 | 1.410 | 0 |
| tied512 | 512 | 0 | 0.939 | 1.520 | 0 |
| tied2048 | 2,048 | 0 | 0.967 | 1.370 | 0 |
| uncentered_sign | 18,496 | 0 | 1.010 | 1.282 | 0 |
| binary | 18,496 | 589824 | 0.231 | 0.705 | 0 |
| ridge | 590,144 | 590080 | 0.785 | 1.333 | 0 |
| nearest | 4,719,168 | 4731904 | 5.604 | 3.991 | 0 |
| tfidf | 23,563 | – | 4.418 | 405.503 | 0 |
| adam4 | 37,952 | 37888 | 0.441 | 1.440 | 0 |
| warm4 | 37,952 | 37888 | 0.277 | 1.556 | 0 |
| rr4 | 37,952 | 37888 | 0.290 | 1.621 | 0 |
| adam8 | 75,840 | 75776 | 0.338 | 1.732 | 0 |
| warm8 | 75,840 | 75776 | 0.332 | 1.588 | 0 |
| rr8 | 75,840 | 75776 | 0.353 | 1.695 | 0 |
| adam16 | 151,616 | 151552 | 0.528 | 1.514 | 0 |
| warm16 | 151,616 | 151552 | 0.502 | 1.512 | 0 |
| rr16 | 151,616 | 151552 | 0.525 | 1.558 | 0 |
| adam64 | 606,272 | 606208 | 1.200 | 1.559 | 0 |
| warm64 | 606,272 | 606208 | 1.194 | 1.586 | 0 |
| rr64 | 606,272 | 606208 | 1.235 | 1.634 | 0 |
| half4 | 19,008 | 37888 | 0.455 | 1.446 | 0 |
| byte8 | 19,072 | 75776 | 0.743 | 2.456 | 0 |
| four15 | 17,944 | 142080 | 0.729 | 2.163 | 0 |

## Switching

The 100 measured transitions use row subsets of a single program. 100/100 were under 20 ms. The separately prepared reference table costs 256 bytes and took 0.0907 s to build along with three component packets of 55,488 bytes combined. The packet covers the entire mask. The starting tensor and expected row digests bind every step. The inverse uses the current weights and the same sign bits. No clean rows are stored. The independent full-head check takes 0.368 s at startup. It is outside individual row checks.

| CPU operation | Median ms | p90 ms | Max ms |
|---|---:|---:|---:|
| preflight | 0.2289 | 0.2322 | 0.2583 |
| write | 0.3695 | 0.3732 | 0.4158 |
| check | 0.2126 | 0.2157 | 0.2192 |
| elapsed | 0.8120 | 0.8187 | 0.8995 |
