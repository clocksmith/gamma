# Recurrent query versus recurrent output

New fits use a query projection in layer 17 and a final output projection in layer 23. Both controls change the output projections of 17 and 23. Each fit sees the same 48 training decisions per group. A run is triggered by fewer than 22 ordered training pairs at the output SVD endpoint.

| Cohort | Output SVD ordered /24 | Query test |
|---|---:|---|
| solo-S2 | 20 | run |
| binding-S2 | 11 | run |
| solo-S4 | 20 | eligible, untested |
| binding-S4 | 15 | eligible, untested |
| binding-S1 | 19 | eligible, untested |

Cells below show **correct decisions / ordered pairs / pairs with both decisions correct**. Training denominators are 48 / 24 / 24. Assessment denominators are 32 / 16 / 16. Unrelated decisions are binary. A change to a previously incorrect answer is distinguished from the loss of a previously correct answer. Results are development measurements.

## solo-S2

Training with the output adapter gave 31 / 20 / 10 (loss 0.5867). The query adapter gave 24 / 11 / 0 (loss 0.6947).

| Arm | Assessment | Corrected vs base | Newly wrong | Retained correct /16 |
|---|---:|---:|---:|---:|
| base | 18 / 6 / 3 | 0 | 0 | 15 |
| svd_lora | 22 / 12 / 6 | 6 | 2 | – |
| plain_lora | 16 / 10 / 1 | 9 | 11 | – |
| query | 16 / 7 / 0 | 2 | 4 | 8 |
| only_query | 19 / 9 / 3 | 2 | 1 | 15 |
| only_output | 16 / 5 / 0 | 2 | 4 | 8 |
| base3 | 18 / 6 / 3 | 0 | 0 | 15 |
| query3 | 16 / 7 / 0 | 2 | 4 | 8 |
| integer3 | 16 / 6 / 0 | 2 | 4 | 8 |
| restored3 | 18 / 6 / 3 | 0 | 0 | 15 |
| icl4 | 16 / 10 / 2 | 9 | 11 | – |
| icl8 | 20 / 12 / 5 | 5 | 3 | – |
| facts | 24 / 15 / 9 | 11 | 5 | – |
| ridge | 14 / 7 / 3 | 6 | 10 | – |
| contrast | 14 / 7 / 3 | 6 | 10 | – |
| fp16 | 18 / 6 / 3 | 0 | 0 | – |

The *base* matches the output study. The query matrix still holds the original values. *Only query* and *only output* remove a term after training the two together. Names ending in 3 refer to a separate state where the query projection has also been converted once to row-scaled integers. Query3 uses the live unmerged adapter, and integer3 uses a reversible merge of its byte factors.

Fit criterion **fail**. Site advantage **fail**. Site advantage with evidence for a query contribution **fail**.

| Change | Decisions flipped | Probe flips | Max absolute logit gap change |
|---|---:|---:|---:|
| base3 to restored3 | 0 | 0 | 0 |
| base to base3 | 0 | 0 | 0.000177383 |
| query3 to integer3 | 0 | 0 | 0.0299015 |
| query to query3 | 0 | 0 | 9.53674e-06 |

| Operation | Arithmetic + refresh (ms) | Check (ms) | Total (ms) |
|---|---:|---:|---:|
| install | 22.149 | 39.607 | 61.756 |
| inverse | 21.476 | 38.378 | 59.854 |

The 2372.31 s run peaked at 31.50 GiB. The training cache used 43,941,888 B. Training after initialization took 1894.56 s. The two edited matrices used 28,311,552 B of codes, 21,504 B of scales and 56,623,104 B of refreshed FP32 compute views. The fixed third projection used 42,476,544 B. The 43,104-byte Q801 packet includes the multipliers and digest. Decimal timings describe one transition each, with no distributional speed claim.

| Arm | Model seconds for 32 decisions | Model seconds for 16 probes |
|---|---:|---:|
| base | 27.188 | 13.423 |
| base3 | 28.191 | 13.476 |
| integer3 | 27.073 | 13.366 |
| only_output | 27.480 | 13.443 |
| only_query | 27.308 | 14.999 |
| query | 27.434 | 15.024 |
| query3 | 27.244 | 13.320 |
| restored3 | 27.157 | 13.569 |

Each pair of times includes the full packed forward, excluding tokenization and the creation of the parent index. See [the cohort receipt](runs/solo-S2.receipt.json) for all case identifiers, matrix hashes and per-stage costs.

## binding-S2

Training with the output adapter gave 24 / 11 / 0 (loss 0.6943). The query adapter gave 24 / 12 / 1 (loss 0.6922).

| Arm | Assessment | Corrected vs base | Newly wrong | Retained correct /16 |
|---|---:|---:|---:|---:|
| base | 16 / 7 / 1 | 0 | 0 | 15 |
| svd_lora | 16 / 9 / 0 | 1 | 1 | – |
| plain_lora | 14 / 6 / 3 | 3 | 5 | – |
| query | 17 / 6 / 1 | 15 | 14 | 15 |
| only_query | 17 / 7 / 2 | 1 | 0 | 15 |
| only_output | 16 / 8 / 0 | 15 | 15 | 15 |
| base3 | 16 / 7 / 1 | 0 | 0 | 15 |
| query3 | 17 / 6 / 1 | 15 | 14 | 15 |
| integer3 | 16 / 8 / 0 | 15 | 15 | 15 |
| restored3 | 16 / 7 / 1 | 0 | 0 | 15 |
| icl4 | 16 / 8 / 5 | 7 | 7 | – |
| icl8 | 17 / 9 / 1 | 2 | 1 | – |
| ridge | 16 / 4 / 0 | 13 | 13 | – |
| contrast | 16 / 4 / 0 | 14 | 14 | – |
| role_ridge | 20 / 9 / 8 | 11 | 7 | – |
| role_contrast | 20 / 10 / 8 | 11 | 7 | – |
| focused | 16 / 7 / 1 | 0 | 0 | – |
| fp16 | 16 / 7 / 1 | 0 | 0 | – |

The *base* matches the output study. The query matrix still holds the original values. *Only query* and *only output* remove a term after training the two together. Names ending in 3 refer to a separate state where the query projection has also been converted once to row-scaled integers. Query3 uses the live unmerged adapter, and integer3 uses a reversible merge of its byte factors.

Fit criterion **fail**. Site advantage **fail**. Site advantage with evidence for a query contribution **fail**.

| Change | Decisions flipped | Probe flips | Max absolute logit gap change |
|---|---:|---:|---:|
| base3 to restored3 | 0 | 0 | 0 |
| base to base3 | 0 | 0 | 0.000177383 |
| query3 to integer3 | 1 | 0 | 0.0310726 |
| query to query3 | 0 | 0 | 0.000331879 |

| Operation | Arithmetic + refresh (ms) | Check (ms) | Total (ms) |
|---|---:|---:|---:|
| install | 29.590 | 42.531 | 72.121 |
| inverse | 21.616 | 38.421 | 60.037 |

The 2617.72 s run peaked at 29.43 GiB. The training cache used 48,844,800 B. Training after initialization took 2099.37 s. The two edited matrices used 28,311,552 B of codes, 21,504 B of scales and 56,623,104 B of refreshed FP32 compute views. The fixed third projection used 42,476,544 B. The 43,104-byte Q801 packet includes the multipliers and digest. Decimal timings describe one transition each, with no distributional speed claim.

| Arm | Model seconds for 32 decisions | Model seconds for 16 probes |
|---|---:|---:|
| base | 31.661 | 13.428 |
| base3 | 31.532 | 13.344 |
| integer3 | 31.409 | 13.392 |
| only_output | 31.666 | 13.401 |
| only_query | 32.794 | 13.390 |
| query | 31.726 | 13.517 |
| query3 | 31.527 | 13.437 |
| restored3 | 31.447 | 13.542 |

Each pair of times includes the full packed forward, excluding tokenization and the creation of the parent index. See [the cohort receipt](runs/binding-S2.receipt.json) for all case identifiers, matrix hashes and per-stage costs.
