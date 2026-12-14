# Two rank-four adapters per development group

The two original panels failed enrollment. This separate retrospective comparison uses every individually eligible policy in each. Solo presents one subject. Binding asks about either of two subjects. S1 tests disagreement, S2 exactly two consequences and S4 effective amendment parity. All results are constrained YES/NO decisions.

## Fitting

Each setting received all 48 examples and 25 full-data updates. The initial loss uses the setting’s own initial factors. Fit requires loss below 0.35 and at least 22 of 24 correctly ordered pairs at the last update.

| Group | Rank four | Initial loss | Final loss | Items / 48 | Ordered / 24 | Pairs / 24 | Fit | Below 0.30 |
|---|---|---:|---:|---:|---:|---:|---|---|
| solo-S2 | svd_lora | 13.14931 | 0.58665 | 31 | 20 | 10 | no | no |
| solo-S2 | plain_lora | 0.97078 | 0.67811 | 24 | 16 | 1 | no | no |
| binding-S2 | svd_lora | 7.04184 | 0.69431 | 24 | 11 | 0 | no | no |
| binding-S2 | plain_lora | 1.36524 | 0.69773 | 22 | 11 | 5 | no | no |
| solo-S4 | svd_lora | 10.82432 | 0.57377 | 27 | 20 | 3 | no | no |
| solo-S4 | plain_lora | 1.52950 | 0.69068 | 22 | 13 | 3 | no | no |
| binding-S4 | svd_lora | 9.40724 | 0.69138 | 24 | 15 | 0 | no | no |
| binding-S4 | plain_lora | 1.62581 | 0.70066 | 26 | 14 | 8 | no | no |
| binding-S1 | svd_lora | 22.75761 | 0.64672 | 25 | 19 | 1 | no | no |
| binding-S1 | plain_lora | 0.76880 | 0.62845 | 26 | 16 | 9 | no | no |

## Validation

Each cell gives correct items / strictly ordered pairs / pairs with both decisions correct, out of 32 / 16 / 16. Offsets use only the 48 fitting scores for that method and the known label balance. No checkpoint choice. An empty cell means a control was absent on that panel.

| Method | solo-S2 | binding-S2 | solo-S4 | binding-S4 | binding-S1 |
|---|---:|---:|---:|---:|---:|
| fp16 | 18 / 6 / 3 | 16 / 7 / 1 | 16 / 6 / 0 | 16 / 6 / 0 | 17 / 9 / 1 |
| q16 | 18 / 6 / 3 | 16 / 7 / 1 | 16 / 6 / 0 | 16 / 6 / 0 | 17 / 9 / 1 |
| q16_offset | 14 / 6 / 1 | 14 / 7 / 3 | 16 / 6 / 3 | 17 / 6 / 4 | 15 / 9 / 5 |
| icl4 | 16 / 10 / 2 | 16 / 8 / 5 | 18 / 8 / 4 | 12 / 4 / 3 | 16 / 8 / 7 |
| icl8 | 20 / 12 / 5 | 17 / 9 / 1 | 20 / 9 / 4 | 15 / 8 / 4 | 21 / 9 / 8 |
| ridge | 14 / 7 / 3 | 16 / 4 / 0 | 19 / 10 / 6 | 16 / 4 / 1 | 18 / 8 / 4 |
| contrast | 14 / 7 / 3 | 16 / 4 / 0 | 20 / 10 / 6 | 16 / 4 / 0 | 18 / 7 / 4 |
| facts | 24 / 15 / 9 |  | 14 / 8 / 1 |  |  |
| role_ridge |  | 20 / 9 / 8 |  | 13 / 6 / 6 | 27 / 13 / 13 |
| role_contrast |  | 20 / 10 / 8 |  | 13 / 6 / 6 | 27 / 13 / 13 |
| focused |  | 16 / 7 / 1 |  | 16 / 6 / 0 | 17 / 8 / 1 |
| svd_lora | 22 / 12 / 6 | 16 / 9 / 0 | 17 / 13 / 1 | 16 / 8 / 0 | 16 / 12 / 0 |
| plain_lora | 16 / 10 / 1 | 14 / 6 / 3 | 15 / 8 / 1 | 13 / 6 / 3 | 17 / 8 / 5 |
| svd_lora_offset | 21 / 12 / 5 | 16 / 9 / 4 | 23 / 13 / 8 | 18 / 8 / 3 | 24 / 12 / 10 |
| plain_lora_offset | 15 / 10 / 3 | 14 / 6 / 3 | 18 / 8 / 7 | 19 / 6 / 5 | 17 / 8 / 5 |

Each row below uses the raw endpoint. Ordered gain compares to Q16. Pair gain compares to the stronger unedited oracle cutoff. Item gain compares to the best of four examples, eight examples or Q16 with its fitting offset. Last two gains compare to the strongest untrained control for that metric, including lexical fits and extra questions when available. Positive gains can have different reference methods.

| Group | Setting | Ordered gain | Pair gain | Item gain | All pair gain | All item gain | Signal | Stronger |
|---|---|---:|---:|---:|---:|---:|---|---|
| solo-S2 | svd_lora | +6 | +3 | +2 | -3 | -2 | no | no |
| solo-S2 | plain_lora | +4 | -2 | -4 | -8 | -8 | no | no |
| binding-S2 | svd_lora | +2 | -5 | -1 | -8 | -4 | no | no |
| binding-S2 | plain_lora | -1 | -2 | -3 | -5 | -6 | no | no |
| solo-S4 | svd_lora | +7 | -4 | -3 | -5 | -3 | no | no |
| solo-S4 | plain_lora | +2 | -4 | -5 | -5 | -5 | no | no |
| binding-S4 | svd_lora | +2 | -6 | -1 | -6 | -1 | no | no |
| binding-S4 | plain_lora | +0 | -3 | -4 | -3 | -4 | no | no |
| binding-S1 | svd_lora | +3 | -8 | -5 | -13 | -11 | no | no |
| binding-S1 | plain_lora | -1 | -3 | -4 | -8 | -10 | no | no |

## Resources

One production-shape CPU process per group. The two methods share a cached prefix. Each arm stores 172,032 bytes of factors and 344,080 bytes of Adam state excluding the current gradients. The initialization column combines the shared prefix, one full gradient and the two SVDs, used to initialize the SVD arm. The parity check is timed separately. Each arm time includes its end-of-training rescore. RSS includes mapped weights. Validation times cover one pass in the recorded order.

| Group | Init s | Parity s | SVD fit s | Plain fit s | Q16 val s | SVD val s | Plain val s | All s | Cache MiB | Peak GiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| solo-S2 | 88.07 | 47.01 | 1911.87 | 1898.19 | 27.33 | 27.38 | 30.19 | 4044.94 | 55.88 | 31.28 |
| binding-S2 | 99.32 | 48.98 | 2103.14 | 2113.59 | 32.26 | 34.08 | 32.54 | 4479.88 | 62.11 | 29.35 |
| solo-S4 | 74.33 | 48.96 | 1593.45 | 1587.98 | 26.59 | 26.50 | 26.38 | 3391.20 | 47.06 | 29.70 |
| binding-S4 | 96.25 | 52.46 | 1892.43 | 1904.41 | 30.04 | 30.03 | 29.91 | 4050.81 | 56.58 | 30.92 |
| binding-S1 | 90.06 | 47.93 | 1916.94 | 1908.13 | 29.48 | 29.77 | 29.08 | 4074.56 | 58.22 | 32.02 |

The original and smaller batches differed by at most 0.26363182 in fitting margin and changed 0 initial decisions. All unedited validation margins replayed exactly. The independent verdict lists corrected and broken records for every method. No evidence of improvement on fresh tasks is available from these groups.
