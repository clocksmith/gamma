> Initial comparison with the 512-byte Walsh program. The 1,024 and 2,048 byte widths were excluded from this interim roster. [Schedule](../primary/PLAN.md).

# Five methods at layer 23, with two recurrent reference adapters

Each column contains 32 public development decisions from a retired panel. Cells give correct items, strictly ordered pairs and pairs with both decisions correct. Denominators are 32, 16 and 16. S1 means disagreement, S2 exactly two consequences, S4 effective amendment parity. Binding includes a second subject. An empty cell means the control was absent.

| Method | solo-S2 | solo-S4 | binding-S2 | binding-S4 | binding-S1 |
|---|---:|---:|---:|---:|---:|
| fp16 | 18 / 6 / 3 | 16 / 6 / 0 | 16 / 7 / 1 | 16 / 6 / 0 | 17 / 9 / 1 |
| q16 | 18 / 6 / 3 | 16 / 6 / 0 | 16 / 7 / 1 | 16 / 6 / 0 | 17 / 9 / 1 |
| q16_offset | 14 / 6 / 1 | 16 / 6 / 3 | 14 / 7 / 3 | 17 / 6 / 4 | 15 / 9 / 5 |
| icl4 | 16 / 10 / 2 | 18 / 8 / 4 | 16 / 8 / 5 | 12 / 4 / 3 | 16 / 8 / 7 |
| icl8 | 20 / 12 / 5 | 20 / 9 / 4 | 17 / 9 / 1 | 15 / 8 / 4 | 21 / 9 / 8 |
| ridge | 14 / 7 / 3 | 19 / 10 / 6 | 16 / 4 / 0 | 16 / 4 / 1 | 18 / 8 / 4 |
| contrast | 14 / 7 / 3 | 20 / 10 / 6 | 16 / 4 / 0 | 16 / 4 / 0 | 18 / 7 / 4 |
| facts | 24 / 15 / 9 | 14 / 8 / 1 |  |  |  |
| role_ridge |  |  | 20 / 9 / 8 | 13 / 6 / 6 | 27 / 13 / 13 |
| role_contrast |  |  | 20 / 10 / 8 | 13 / 6 / 6 | 27 / 13 / 13 |
| focused |  |  | 16 / 7 / 1 | 16 / 6 / 0 | 17 / 8 / 1 |
| fixed_one | 18 / 5 / 3 | 16 / 8 / 0 | 16 / 7 / 1 | 16 / 6 / 0 | 17 / 9 / 1 |
| fixed_one_offset | 14 / 5 / 1 | 16 / 8 / 3 | 16 / 7 / 4 | 20 / 6 / 5 | 16 / 9 / 6 |
| rank_four | 21 / 12 / 5 | 20 / 11 / 5 | 18 / 8 / 2 | 15 / 7 / 1 | 19 / 11 / 4 |
| rank_four_offset | 21 / 12 / 5 | 20 / 11 / 5 | 18 / 8 / 2 | 15 / 7 / 1 | 19 / 11 / 4 |
| svd_lora | 22 / 12 / 6 | 17 / 13 / 1 | 16 / 9 / 0 | 16 / 8 / 0 | 16 / 12 / 0 |
| svd_lora_offset | 21 / 12 / 5 | 23 / 13 / 8 | 16 / 9 / 4 | 18 / 8 / 3 | 24 / 12 / 10 |
| plain_lora | 16 / 10 / 1 | 15 / 8 / 1 | 14 / 6 / 3 | 13 / 6 / 3 | 17 / 8 / 5 |
| plain_lora_offset | 15 / 10 / 3 | 18 / 8 / 7 | 14 / 6 / 3 | 19 / 6 / 5 | 17 / 8 / 5 |
| translation | 15 / 5 / 1 | 18 / 9 / 5 | 15 / 7 / 3 | 20 / 6 / 5 | 15 / 9 / 5 |
| translation_offset | 15 / 5 / 1 | 18 / 9 / 5 | 16 / 7 / 4 | 19 / 6 / 5 | 15 / 9 / 5 |
| coupling | 15 / 6 / 1 | 19 / 9 / 6 | 17 / 7 / 4 | 17 / 6 / 4 | 15 / 9 / 5 |
| coupling_offset | 14 / 6 / 1 | 18 / 9 / 5 | 14 / 7 / 3 | 16 / 6 / 4 | 15 / 9 / 5 |
| placebo | 15 / 6 / 1 | 18 / 9 / 5 | 15 / 7 / 3 | 18 / 6 / 5 | 15 / 9 / 5 |
| placebo_offset | 14 / 6 / 1 | 18 / 9 / 5 | 15 / 7 / 3 | 17 / 6 / 4 | 15 / 9 / 5 |
| walsh512 | 15 / 8 / 1 | 16 / 10 / 3 | 18 / 8 / 3 | 19 / 6 / 3 | 17 / 9 / 6 |
| walsh512_offset | 14 / 8 / 1 | 21 / 10 / 7 | 15 / 8 / 4 | 19 / 6 / 5 | 17 / 9 / 6 |

## Direct comparison with trained adapters

The integer program uses its original zero cutoff. Each adapter gets two cuts, zero and its own fitting intercept. Each lead uses the largest adapter count for that metric, which can come from different adapters. Both leads must be positive. Fit in this table means at least one rank-four adapter achieved training loss < 0.35 and at least 22/24 ordered training pairs. Retention gives correct out of 16, then how many previously correct answers were lost. The final column requires every additional test on the conditional program. The two other programs are controls.

| Group | Program | Items | Complete | Both | Fit | Keep / lost | Full test |
|---|---:|---:|---:|---:|---:|---:|---:|
| solo-S2 | translation | -7 | -5 | no | yes | 15 / 0 |  |
| solo-S2 | coupling | -7 | -5 | no | yes | 15 / 0 | no |
| solo-S2 | placebo | -7 | -5 | no | yes | 15 / 0 |  |
| solo-S4 | translation | -5 | -3 | no | yes | 15 / 0 |  |
| solo-S4 | coupling | -4 | -2 | no | yes | 15 / 0 | no |
| solo-S4 | placebo | -5 | -3 | no | yes | 15 / 0 |  |
| binding-S2 | translation | -3 | -1 | no | yes | 15 / 0 |  |
| binding-S2 | coupling | -1 | +0 | no | yes | 15 / 0 | no |
| binding-S2 | placebo | -3 | -1 | no | yes | 15 / 0 |  |
| binding-S4 | translation | +0 | +0 | no | yes | 15 / 0 |  |
| binding-S4 | coupling | -3 | -1 | no | yes | 15 / 0 | no |
| binding-S4 | placebo | -2 | +0 | no | yes | 15 / 0 |  |
| binding-S1 | translation | -9 | -5 | no | yes | 15 / 0 |  |
| binding-S1 | coupling | -9 | -5 | no | yes | 15 / 0 | no |
| binding-S1 | placebo | -9 | -5 | no | yes | 15 / 0 |  |

## Exactly matched movement

Here the comparison uses raw cutoffs on both sides. Show corrections and new errors by the conditional edit relative to each alternative. See verdict.json for every item ID, both cutoffs and the check against the stronger controls.

| Group | Reference | Fixed | Broken | Gained pairs | Lost pairs |
|---|---:|---:|---:|---:|---:|
| solo-S2 | q16 | 2 | 5 | 1 | 3 |
| solo-S2 | translation | 0 | 0 | 0 | 0 |
| solo-S2 | placebo | 0 | 0 | 0 | 0 |
| solo-S2 | fixed_one | 2 | 5 | 1 | 3 |
| solo-S2 | rank_four | 7 | 13 | 1 | 5 |
| solo-S2 | svd_lora | 1 | 8 | 0 | 5 |
| solo-S2 | plain_lora | 6 | 7 | 1 | 1 |
| solo-S4 | q16 | 9 | 6 | 6 | 0 |
| solo-S4 | translation | 1 | 0 | 1 | 0 |
| solo-S4 | placebo | 1 | 0 | 1 | 0 |
| solo-S4 | fixed_one | 9 | 6 | 6 | 0 |
| solo-S4 | rank_four | 7 | 8 | 4 | 3 |
| solo-S4 | svd_lora | 8 | 6 | 5 | 0 |
| solo-S4 | plain_lora | 9 | 5 | 5 | 0 |
| binding-S2 | q16 | 3 | 2 | 3 | 0 |
| binding-S2 | translation | 2 | 0 | 1 | 0 |
| binding-S2 | placebo | 2 | 0 | 1 | 0 |
| binding-S2 | fixed_one | 3 | 2 | 3 | 0 |
| binding-S2 | rank_four | 3 | 4 | 3 | 1 |
| binding-S2 | svd_lora | 4 | 3 | 4 | 0 |
| binding-S2 | plain_lora | 3 | 0 | 1 | 0 |
| binding-S4 | q16 | 7 | 6 | 4 | 0 |
| binding-S4 | translation | 0 | 3 | 0 | 1 |
| binding-S4 | placebo | 0 | 1 | 0 | 1 |
| binding-S4 | fixed_one | 7 | 6 | 4 | 0 |
| binding-S4 | rank_four | 7 | 5 | 4 | 1 |
| binding-S4 | svd_lora | 7 | 6 | 4 | 0 |
| binding-S4 | plain_lora | 6 | 2 | 1 | 0 |
| binding-S1 | q16 | 4 | 6 | 4 | 0 |
| binding-S1 | translation | 0 | 0 | 0 | 0 |
| binding-S1 | placebo | 0 | 0 | 0 | 0 |
| binding-S1 | fixed_one | 4 | 6 | 4 | 0 |
| binding-S1 | rank_four | 6 | 10 | 3 | 2 |
| binding-S1 | svd_lora | 5 | 6 | 5 | 0 |
| binding-S1 | plain_lora | 3 | 5 | 2 | 2 |

## Optimization and controls

Every terminal method received 48 training items and 25 updates targeting margins ±2. Fitting cells use 48 / 24 / 24. Loss denotes binary cross-entropy for comparison with the recurrent adapters. Misses count how often the local model predicted an improvement in squared error and the next exact score showed none. Movement is relative to the unedited projection. Crossings count pairs where the first change alters how the second sign acts. A zero count means no such dependence on that run.

| Group | Method | Fit | Loss | Fitted | Movement | Misses | Crossings | Fit s | Dev s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| solo-S2 | translation | 27 / 10 / 6 | 0.7934 | no | 0.4849% | 2 | 0 | 40.78 | 29.16 |
| solo-S2 | coupling | 28 / 9 / 7 | 0.8221 | no | 0.4849% | 0 | 5341 | 41.05 | 29.16 |
| solo-S2 | placebo | 28 / 9 / 7 | 0.8116 | no | 0.4849% | 0 | 0 | 43.08 | 28.72 |
| solo-S2 | fixed_one | 30 / 11 / 7 | 0.9219 | no | 0.4849% | 5 |  | 37.48 | 28.72 |
| solo-S2 | rank_four | 48 / 24 / 24 | 0.1269 | yes | 5.6441% | 5 |  | 37.77 | 28.78 |
| solo-S4 | translation | 29 / 12 / 9 | 0.7144 | no | 0.4849% | 0 | 0 | 39.31 | 26.96 |
| solo-S4 | coupling | 27 / 12 / 8 | 0.7350 | no | 0.4849% | 0 | 5310 | 40.89 | 26.89 |
| solo-S4 | placebo | 27 / 12 / 8 | 0.7276 | no | 0.4849% | 0 | 0 | 42.90 | 27.01 |
| solo-S4 | fixed_one | 25 / 14 / 1 | 1.4164 | no | 0.4849% | 6 |  | 36.76 | 26.60 |
| solo-S4 | rank_four | 48 / 24 / 24 | 0.1269 | yes | 7.2129% | 3 |  | 36.87 | 26.84 |
| binding-S2 | translation | 21 / 12 / 5 | 0.7754 | no | 0.4849% | 1 | 0 | 40.94 | 33.23 |
| binding-S2 | coupling | 21 / 12 / 5 | 0.7916 | no | 0.4849% | 0 | 5299 | 41.53 | 33.58 |
| binding-S2 | placebo | 21 / 12 / 5 | 0.7856 | no | 0.4849% | 0 | 0 | 43.58 | 33.42 |
| binding-S2 | fixed_one | 24 / 11 / 0 | 1.3048 | no | 0.4849% | 6 |  | 37.75 | 32.68 |
| binding-S2 | rank_four | 48 / 24 / 24 | 0.1269 | yes | 9.4198% | 6 |  | 37.78 | 33.14 |
| binding-S4 | translation | 27 / 13 / 9 | 0.7377 | no | 0.4849% | 0 | 0 | 40.07 | 31.45 |
| binding-S4 | coupling | 26 / 13 / 8 | 0.7562 | no | 0.4849% | 1 | 5346 | 41.12 | 31.63 |
| binding-S4 | placebo | 25 / 13 / 8 | 0.7515 | no | 0.4849% | 0 | 0 | 43.02 | 31.94 |
| binding-S4 | fixed_one | 24 / 13 / 0 | 1.5208 | no | 0.4849% | 2 |  | 37.35 | 31.81 |
| binding-S4 | rank_four | 48 / 24 / 24 | 0.1269 | yes | 6.7812% | 1 |  | 37.86 | 32.01 |
| binding-S1 | translation | 31 / 17 / 13 | 0.6414 | no | 0.4849% | 1 | 0 | 40.90 | 30.95 |
| binding-S1 | coupling | 30 / 16 / 13 | 0.6536 | no | 0.4849% | 1 | 5380 | 41.32 | 30.90 |
| binding-S1 | placebo | 31 / 17 / 13 | 0.6493 | no | 0.4849% | 0 | 0 | 42.61 | 30.58 |
| binding-S1 | fixed_one | 28 / 15 / 5 | 0.7317 | no | 0.4849% | 3 |  | 37.54 | 31.11 |
| binding-S1 | rank_four | 48 / 24 / 24 | 0.1264 | yes | 5.5938% | 7 |  | 38.17 | 30.77 |

## Replay checks and cost

Parity compares the cached derivative to the full weight derivative on the first batch, and the largest absolute endpoint discrepancy across five final fits. Equivalence compares the installed translation to an external rank-one computation on development and retention. Hash verification is included in both transitions. Report all single observations. These CPU times do not estimate steady-state GPU speed.

| Group | Gradient | Endpoint | Equivalent | Cache B | Cache s | Peak GiB | Apply ms | Undo ms | Total s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| solo-S2 | 7.64e-07 | 3.81e-06 | 3.81e-06 | 82550784 | 59.10 | 19.80 | 55.79 | 56.70 | 613.5 |
| solo-S4 | 3.18e-07 | 3.81e-06 | 5.72e-06 | 71577600 | 49.36 | 19.81 | 70.82 | 57.52 | 575.7 |
| binding-S2 | 4.23e-07 | 1.91e-06 | 3.81e-06 | 90313728 | 63.82 | 19.92 | 61.55 | 59.16 | 655.9 |
| binding-S4 | 3.28e-07 | 5.72e-06 | 3.81e-06 | 83426304 | 59.33 | 19.83 | 66.20 | 55.81 | 626.7 |
| binding-S1 | 5.96e-07 | 2.15e-06 | 5.72e-06 | 85469184 | 60.36 | 19.92 | 59.87 | 55.93 | 622.0 |

Each integer packet includes 64 header and check bytes and 384 bytes of column signs. Each depends on two existing readout rows (9,216 half-precision bytes) and the pinned quantized base. Decoding derives 4,608 bytes of integer amplitudes. The two-site reference retains integer codes and a separate FP32 computation view. Here a 448-byte file is a transmission cost. The cache column counts full and reduced fitting tensors, excluding the model, allocator slack, paths, signs, gradients and temporary products. The resident maximum includes the process and memory-mapped weights.
