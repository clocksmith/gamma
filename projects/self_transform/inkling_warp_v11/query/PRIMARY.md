> Initial comparison with the 512-byte Walsh program. The 1,024 and 2,048 byte widths were excluded from this interim roster. [Schedule](../primary/PLAN.md).

# Changing the final attention query

The five development tasks retain their original splits. All comparisons start from the same two quantized output projections. Each new arm also uses pair-scaled layer 23 query weights. A pair is complete only when both answers are correct. The query adapter fits if training loss is below 0.35 and at least 22 of its 24 training pairs have the right order.

## Results against rank-four query LoRA

| Group | LoRA fit | More correct and complete than both cutoffs | Both conditions | No collateral or base loss | Beats every control |
|---|---|---|---|---|---|
| solo-S2 | yes | no | no | no | no |
| solo-S4 | yes | no | no | yes | no |
| binding-S2 | yes | no | no | yes | no |
| binding-S4 | yes | yes | yes | yes | no |
| binding-S1 | yes | no | no | yes | no |

The prespecified effect on binding with the trained comparator failed. The stricter comparison with every alternative failed.

## Decisions and unrelated questions

| Group | Method | Fit loss | Fit ordered /24 | Val correct /32 | Ordered /16 | Complete /16 | Unrelated /16 | Lost from original |
|---|---|---|---|---|---|---|---|---|
| solo-S2 | Quantized base | 0.97082 | 9 | 18 | 6 | 3 | 15 | 0 |
| solo-S2 | QR01 | 0.75936 | 10 | 15 | 6 | 1 | 15 | 0 |
| solo-S2 | Rank-four LoRA | 0.12693 | 24 | 21 | 13 | 7 | 13 | 2 |
| solo-S2 | Real angles | 0.92891 | 10 | 18 | 6 | 3 | 15 | 0 |
| solo-S2 | Activation only | – | – | 15 | 6 | 1 | 15 | 0 |
| solo-S2 | Restored | – | – | 18 | 6 | 3 | 15 | 0 |
| solo-S4 | Quantized base | 1.52963 | 12 | 16 | 6 | 0 | 15 | 0 |
| solo-S4 | QR01 | 0.71042 | 13 | 19 | 9 | 6 | 15 | 0 |
| solo-S4 | Rank-four LoRA | 0.12693 | 24 | 22 | 13 | 7 | 14 | 1 |
| solo-S4 | Real angles | 1.58010 | 14 | 16 | 6 | 0 | 15 | 0 |
| solo-S4 | Activation only | – | – | 19 | 9 | 6 | 15 | 0 |
| solo-S4 | Restored | – | – | 16 | 6 | 0 | 15 | 0 |
| binding-S2 | Quantized base | 1.36529 | 11 | 16 | 7 | 1 | 15 | 0 |
| binding-S2 | QR01 | 0.78420 | 11 | 16 | 7 | 3 | 15 | 0 |
| binding-S2 | Rank-four LoRA | 0.12693 | 24 | 20 | 12 | 5 | 12 | 3 |
| binding-S2 | Real angles | 1.33519 | 11 | 16 | 7 | 1 | 15 | 0 |
| binding-S2 | Activation only | – | – | 16 | 7 | 3 | 15 | 0 |
| binding-S2 | Restored | – | – | 16 | 7 | 1 | 15 | 0 |
| binding-S4 | Quantized base | 1.62593 | 12 | 16 | 6 | 0 | 15 | 0 |
| binding-S4 | QR01 | 0.73682 | 11 | 21 | 6 | 5 | 15 | 0 |
| binding-S4 | Rank-four LoRA | 0.12693 | 24 | 14 | 6 | 3 | 15 | 0 |
| binding-S4 | Real angles | 1.51208 | 13 | 16 | 6 | 0 | 15 | 0 |
| binding-S4 | Activation only | – | – | 21 | 6 | 5 | 15 | 0 |
| binding-S4 | Restored | – | – | 16 | 6 | 0 | 15 | 0 |
| binding-S1 | Quantized base | 0.76884 | 15 | 17 | 9 | 1 | 15 | 0 |
| binding-S1 | QR01 | 0.64560 | 16 | 17 | 9 | 6 | 15 | 0 |
| binding-S1 | Rank-four LoRA | 0.12694 | 24 | 20 | 9 | 5 | 14 | 1 |
| binding-S1 | Real angles | 0.73256 | 15 | 17 | 9 | 1 | 15 | 0 |
| binding-S1 | Activation only | – | – | 17 | 9 | 6 | 15 | 0 |
| binding-S1 | Restored | – | – | 17 | 9 | 1 | 15 | 0 |

## Quantization and readout differences

| Group | Grid alone, switched /32 | QR01 vs activation /32 | Same comparison /16 unrelated | Largest validation margin difference | Changed integer words | Active pairs /1,536 | Relative movement | Relative rounding error |
|---|---|---|---|---|---|---|---|---|
| solo-S2 | 0 | 0 | 0 | 0.00017929 | 6866667 | 1492 | 12.29645% | 0.09678% |
| solo-S4 | 0 | 0 | 0 | 0.00033569 | 6926435 | 1505 | 12.34991% | 0.09667% |
| binding-S2 | 0 | 0 | 0 | 0.00024605 | 6921968 | 1504 | 12.34580% | 0.09660% |
| binding-S4 | 0 | 0 | 0 | 0.00048828 | 6894065 | 1498 | 12.32116% | 0.09681% |
| binding-S1 | 0 | 0 | 0 | 0.00014877 | 6884976 | 1496 | 12.31292% | 0.09677% |

The activation version applies the same signs before query normalization. Movement is the Frobenius norm of the realized weight change divided by the starting norm. The last column divides the rounding residual by the norm of the ideal rotation change. The installed program costs 448 bytes. The code tensor takes 14,155,776 bytes, the 1,536 pair scales take 6,144 bytes, and a full FP32 computation view takes 28,311,552 bytes. The inverse consumes the same program and current codes. It restores the quantized state.

## All differences against QR01

| Group | Comparator | QR01 gain, records | QR01 gain, complete pairs | Both positive |
|---|---|---|---|---|
| solo-S2 | svd_lora | -7 | -5 | no |
| solo-S2 | plain_lora | -1 | +0 | no |
| solo-S2 | fp16 | -3 | -2 | no |
| solo-S2 | q16 | -3 | -2 | no |
| solo-S2 | icl4 | -1 | -1 | no |
| solo-S2 | icl8 | -5 | -4 | no |
| solo-S2 | ridge | +1 | -2 | no |
| solo-S2 | contrast | +1 | -2 | no |
| solo-S2 | facts | -9 | -8 | no |
| solo-S2 | q16_offset | +1 | +0 | no |
| solo-S2 | svd_lora_offset | -6 | -4 | no |
| solo-S2 | plain_lora_offset | +0 | -2 | no |
| solo-S2 | int8_svd | -7 | -5 | no |
| solo-S2 | int8_plain | -1 | +0 | no |
| solo-S2 | walsh512 | +0 | +0 | no |
| solo-S2 | walsh512_offset | +1 | +0 | no |
| solo-S2 | translation | +0 | +0 | no |
| solo-S2 | translation_offset | +0 | +0 | no |
| solo-S2 | coupling | +0 | +0 | no |
| solo-S2 | coupling_offset | +1 | +0 | no |
| solo-S2 | placebo | +0 | +0 | no |
| solo-S2 | placebo_offset | +1 | +0 | no |
| solo-S2 | fixed_one | -3 | -2 | no |
| solo-S2 | fixed_one_offset | +1 | +0 | no |
| solo-S2 | rank_four | -6 | -4 | no |
| solo-S2 | rank_four_offset | -6 | -4 | no |
| solo-S2 | qbase | -3 | -2 | no |
| solo-S2 | qbase_offset | +1 | +0 | no |
| solo-S2 | lora | -6 | -6 | no |
| solo-S2 | lora_offset | -6 | -6 | no |
| solo-S2 | angles | -3 | -2 | no |
| solo-S2 | angles_offset | +1 | +0 | no |
| solo-S2 | activation | +0 | +0 | no |
| solo-S4 | svd_lora | +2 | +5 | yes |
| solo-S4 | plain_lora | +4 | +5 | yes |
| solo-S4 | fp16 | +3 | +6 | yes |
| solo-S4 | q16 | +3 | +6 | yes |
| solo-S4 | icl4 | +1 | +2 | yes |
| solo-S4 | icl8 | -1 | +2 | no |
| solo-S4 | ridge | +0 | +0 | no |
| solo-S4 | contrast | -1 | +0 | no |
| solo-S4 | facts | +5 | +5 | yes |
| solo-S4 | q16_offset | +3 | +3 | yes |
| solo-S4 | svd_lora_offset | -4 | -2 | no |
| solo-S4 | plain_lora_offset | +1 | -1 | no |
| solo-S4 | int8_svd | +2 | +5 | yes |
| solo-S4 | int8_plain | +4 | +5 | yes |
| solo-S4 | walsh512 | +3 | +3 | yes |
| solo-S4 | walsh512_offset | -2 | -1 | no |
| solo-S4 | translation | +1 | +1 | yes |
| solo-S4 | translation_offset | +1 | +1 | yes |
| solo-S4 | coupling | +0 | +0 | no |
| solo-S4 | coupling_offset | +1 | +1 | yes |
| solo-S4 | placebo | +1 | +1 | yes |
| solo-S4 | placebo_offset | +1 | +1 | yes |
| solo-S4 | fixed_one | +3 | +6 | yes |
| solo-S4 | fixed_one_offset | +3 | +3 | yes |
| solo-S4 | rank_four | -1 | +1 | no |
| solo-S4 | rank_four_offset | -1 | +1 | no |
| solo-S4 | qbase | +3 | +6 | yes |
| solo-S4 | qbase_offset | +3 | +3 | yes |
| solo-S4 | lora | -3 | -1 | no |
| solo-S4 | lora_offset | -3 | -1 | no |
| solo-S4 | angles | +3 | +6 | yes |
| solo-S4 | angles_offset | +3 | +3 | yes |
| solo-S4 | activation | +0 | +0 | no |
| binding-S2 | svd_lora | +0 | +3 | no |
| binding-S2 | plain_lora | +2 | +0 | no |
| binding-S2 | fp16 | +0 | +2 | no |
| binding-S2 | q16 | +0 | +2 | no |
| binding-S2 | icl4 | +0 | -2 | no |
| binding-S2 | icl8 | -1 | +2 | no |
| binding-S2 | ridge | +0 | +3 | no |
| binding-S2 | contrast | +0 | +3 | no |
| binding-S2 | role_ridge | -4 | -5 | no |
| binding-S2 | role_contrast | -4 | -5 | no |
| binding-S2 | focused | +0 | +2 | no |
| binding-S2 | q16_offset | +2 | +0 | no |
| binding-S2 | svd_lora_offset | +0 | -1 | no |
| binding-S2 | plain_lora_offset | +2 | +0 | no |
| binding-S2 | int8_svd | +0 | +3 | no |
| binding-S2 | int8_plain | +2 | +0 | no |
| binding-S2 | walsh512 | -2 | +0 | no |
| binding-S2 | walsh512_offset | +1 | -1 | no |
| binding-S2 | translation | +1 | +0 | no |
| binding-S2 | translation_offset | +0 | -1 | no |
| binding-S2 | coupling | -1 | -1 | no |
| binding-S2 | coupling_offset | +2 | +0 | no |
| binding-S2 | placebo | +1 | +0 | no |
| binding-S2 | placebo_offset | +1 | +0 | no |
| binding-S2 | fixed_one | +0 | +2 | no |
| binding-S2 | fixed_one_offset | +0 | -1 | no |
| binding-S2 | rank_four | -2 | +1 | no |
| binding-S2 | rank_four_offset | -2 | +1 | no |
| binding-S2 | qbase | +0 | +2 | no |
| binding-S2 | qbase_offset | +2 | +0 | no |
| binding-S2 | lora | -4 | -2 | no |
| binding-S2 | lora_offset | -4 | -2 | no |
| binding-S2 | angles | +0 | +2 | no |
| binding-S2 | angles_offset | +2 | +0 | no |
| binding-S2 | activation | +0 | +0 | no |
| binding-S4 | svd_lora | +5 | +5 | yes |
| binding-S4 | plain_lora | +8 | +2 | yes |
| binding-S4 | fp16 | +5 | +5 | yes |
| binding-S4 | q16 | +5 | +5 | yes |
| binding-S4 | icl4 | +9 | +2 | yes |
| binding-S4 | icl8 | +6 | +1 | yes |
| binding-S4 | ridge | +5 | +4 | yes |
| binding-S4 | contrast | +5 | +5 | yes |
| binding-S4 | role_ridge | +8 | -1 | no |
| binding-S4 | role_contrast | +8 | -1 | no |
| binding-S4 | focused | +5 | +5 | yes |
| binding-S4 | q16_offset | +4 | +1 | yes |
| binding-S4 | svd_lora_offset | +3 | +2 | yes |
| binding-S4 | plain_lora_offset | +2 | +0 | no |
| binding-S4 | int8_svd | +5 | +5 | yes |
| binding-S4 | int8_plain | +9 | +2 | yes |
| binding-S4 | walsh512 | +2 | +2 | yes |
| binding-S4 | walsh512_offset | +2 | +0 | no |
| binding-S4 | translation | +1 | +0 | no |
| binding-S4 | translation_offset | +2 | +0 | no |
| binding-S4 | coupling | +4 | +1 | yes |
| binding-S4 | coupling_offset | +5 | +1 | yes |
| binding-S4 | placebo | +3 | +0 | no |
| binding-S4 | placebo_offset | +4 | +1 | yes |
| binding-S4 | fixed_one | +5 | +5 | yes |
| binding-S4 | fixed_one_offset | +1 | +0 | no |
| binding-S4 | rank_four | +6 | +4 | yes |
| binding-S4 | rank_four_offset | +6 | +4 | yes |
| binding-S4 | qbase | +5 | +5 | yes |
| binding-S4 | qbase_offset | +4 | +1 | yes |
| binding-S4 | lora | +7 | +2 | yes |
| binding-S4 | lora_offset | +7 | +2 | yes |
| binding-S4 | angles | +5 | +5 | yes |
| binding-S4 | angles_offset | +3 | +1 | yes |
| binding-S4 | activation | +0 | +0 | no |
| binding-S1 | svd_lora | +1 | +6 | yes |
| binding-S1 | plain_lora | +0 | +1 | no |
| binding-S1 | fp16 | +0 | +5 | no |
| binding-S1 | q16 | +0 | +5 | no |
| binding-S1 | icl4 | +1 | -1 | no |
| binding-S1 | icl8 | -4 | -2 | no |
| binding-S1 | ridge | -1 | +2 | no |
| binding-S1 | contrast | -1 | +2 | no |
| binding-S1 | role_ridge | -10 | -7 | no |
| binding-S1 | role_contrast | -10 | -7 | no |
| binding-S1 | focused | +0 | +5 | no |
| binding-S1 | q16_offset | +2 | +1 | yes |
| binding-S1 | svd_lora_offset | -7 | -4 | no |
| binding-S1 | plain_lora_offset | +0 | +1 | no |
| binding-S1 | int8_svd | +1 | +6 | yes |
| binding-S1 | int8_plain | -1 | +0 | no |
| binding-S1 | walsh512 | +0 | +0 | no |
| binding-S1 | walsh512_offset | +0 | +0 | no |
| binding-S1 | translation | +2 | +1 | yes |
| binding-S1 | translation_offset | +2 | +1 | yes |
| binding-S1 | coupling | +2 | +1 | yes |
| binding-S1 | coupling_offset | +2 | +1 | yes |
| binding-S1 | placebo | +2 | +1 | yes |
| binding-S1 | placebo_offset | +2 | +1 | yes |
| binding-S1 | fixed_one | +0 | +5 | no |
| binding-S1 | fixed_one_offset | +1 | +0 | no |
| binding-S1 | rank_four | -2 | +2 | no |
| binding-S1 | rank_four_offset | -2 | +2 | no |
| binding-S1 | qbase | +0 | +5 | no |
| binding-S1 | qbase_offset | +2 | +1 | yes |
| binding-S1 | lora | -3 | +1 | no |
| binding-S1 | lora_offset | -3 | +1 | no |
| binding-S1 | angles | +0 | +5 | no |
| binding-S1 | angles_offset | +2 | +1 | yes |
| binding-S1 | activation | +0 | +0 | no |

Offset rows set the intercept on training responses alone. The test against query LoRA requires beating both its unshifted and shifted forms. The broad comparison includes both recurrent recipes, prior methods and competing decision rules. Methods have different resources.

## Elapsed times and process costs

| Group | Cache s | Cache MiB | QR01 fit s | Real fit s | LoRA fit s | Install ms | Undo ms | Whole job s | Peak GiB |
|---|---|---|---|---|---|---|---|---|---|
| solo-S2 | 58.182 | 164.080 | 44.621 | 38.125 | 38.434 | 109.930 | 79.273 | 438.428 | 19.867 |
| solo-S4 | 49.162 | 144.911 | 43.901 | 37.283 | 37.332 | 76.163 | 75.265 | 420.224 | 19.826 |
| binding-S2 | 63.446 | 182.331 | 44.787 | 38.441 | 38.732 | 77.477 | 76.577 | 467.042 | 19.978 |
| binding-S4 | 58.549 | 166.317 | 44.771 | 38.387 | 38.200 | 75.437 | 80.639 | 451.759 | 19.939 |
| binding-S1 | 60.156 | 171.787 | 44.962 | 38.669 | 39.226 | 75.208 | 89.761 | 454.078 | 19.977 |

## Full validation passes in seconds

| Group | Quantized base | QR01 | Rank-four LoRA | Real angles | Activation only | Restored |
|---|---|---|---|---|---|---|
| solo-S2 | 27.788 | 28.081 | 28.122 | 27.941 | 28.071 | 27.902 |
| solo-S4 | 26.961 | 27.409 | 27.154 | 27.224 | 27.212 | 27.014 |
| binding-S2 | 31.348 | 31.970 | 32.160 | 31.889 | 31.483 | 31.616 |
| binding-S4 | 30.223 | 30.345 | 30.102 | 30.789 | 30.138 | 30.130 |
| binding-S1 | 30.023 | 30.571 | 29.986 | 29.760 | 30.294 | 29.835 |

The five install and inverse readings come from individual validations. All results use CPU arithmetic. No speed distribution or blind policy result follows from these readings.
