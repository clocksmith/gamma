> Initial comparison with the 512-byte Walsh program. The 1,024 and 2,048 byte widths were excluded from this interim roster. [Schedule](../primary/PLAN.md).

# Independently learned integer changes and reversible adapter deployment

These are public development cases. The raw decision is YES for a strictly positive margin. S1 checks disagreement, S2 exactly two findings, S4 parity of effective amendments. Solo concerns one subject. Binding requires identifying a specified subject. Each contrast contains two opposite decisions. A complete contrast needs both answers right. Ordering requires a strictly higher margin on the positive case.

## Did each method learn the fitting pairs?

Each endpoint uses 25 full-data updates. Fit requires final binary cross-entropy below 0.35 and at least 22 ordered pairs.

| Group | Method | Loss | Correct / ordered / complete (48 / 24 / 24) | Fit |
|---|---:|---:|---:|---:|
| solo-S2 | svd_lora | 0.58665 | 31 / 20 / 10 | no |
| solo-S2 | plain_lora | 0.67811 | 24 / 16 / 1 | no |
| solo-S2 | walsh512 | 0.81483 | 26 / 11 / 4 | no |
| solo-S4 | svd_lora | 0.57377 | 27 / 20 / 3 | no |
| solo-S4 | plain_lora | 0.69068 | 22 / 13 / 3 | no |
| solo-S4 | walsh512 | 0.82422 | 29 / 14 / 7 | no |
| binding-S2 | svd_lora | 0.69431 | 24 / 11 / 0 | no |
| binding-S2 | plain_lora | 0.69773 | 22 / 11 / 5 | no |
| binding-S2 | walsh512 | 0.89498 | 27 / 11 / 5 | no |
| binding-S4 | svd_lora | 0.69138 | 24 / 15 / 0 | no |
| binding-S4 | plain_lora | 0.70066 | 26 / 14 / 8 | no |
| binding-S4 | walsh512 | 0.91402 | 27 / 14 / 4 | no |
| binding-S1 | svd_lora | 0.64672 | 25 / 19 / 1 | no |
| binding-S1 | plain_lora | 0.62845 | 26 / 16 / 9 | no |
| binding-S1 | walsh512 | 0.66009 | 28 / 16 / 11 | no |

## Which decisions transfer?

Each cell gives correct / ordered / complete, out of 32 / 16 / 16. Offsets use the same 48 fitting scores for that method. They are extra controls for LoRA and diagnostic only for the integer method. Empty cells indicate controls unavailable on the corresponding panel.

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
| walsh512 | 15 / 8 / 1 | 18 / 8 / 3 | 16 / 10 / 3 | 19 / 6 / 3 | 17 / 9 / 6 |
| walsh512_offset | 14 / 8 / 1 | 15 / 8 / 4 | 21 / 10 / 7 | 19 / 6 / 5 | 17 / 9 / 6 |
| int8_svd | 22 / 12 / 6 | 16 / 9 / 0 | 17 / 13 / 1 | 16 / 7 / 0 | 16 / 12 / 0 |
| int8_plain | 16 / 10 / 1 | 14 / 6 / 3 | 15 / 8 / 1 | 12 / 6 / 3 | 18 / 8 / 6 |

### Direct comparison with both trained adapters

Differences compare raw WH01 with the largest counts among both adapters at zero and at their own fitting offsets. Reference winners can differ by metric. A local win requires strict gains on both counts. The stronger screen additionally requires the training, control and unrelated question checks. A win over two underfits cannot establish superiority to a well-trained adapter.

| Group | Packet | Any LoRA fit | Item gain | Pair gain | Local win | Beats controls | Breaks | Strict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| solo-S2 | walsh512 | no | -7 | -5 | no | no | 0 | no |
| binding-S2 | walsh512 | no | +2 | -1 | no | no | 0 | no |
| solo-S4 | walsh512 | no | -7 | -5 | no | no | 0 | no |
| binding-S4 | walsh512 | no | +0 | -2 | no | no | 0 | no |
| binding-S1 | walsh512 | no | -7 | -4 | no | no | 0 | no |

### Deploying each LoRA as a reversible integer program

I801 uses 43,104 bytes, including the header, integer factors and multipliers. Each reference is that particular 172,032-byte float adapter with the same Q16 base. A ratio at or above 98% concerns correct count only. Different decisions can give the same count.

| Group | Source | Float | Integer | Fixed | Lost | Pair change | 98% | Max margin change |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| solo-S2 | svd_lora | 22 | 22 | 0 | 0 | 0 | yes | 0.93100 |
| solo-S2 | plain_lora | 16 | 16 | 0 | 0 | 0 | yes | 0.01203 |
| binding-S2 | svd_lora | 16 | 16 | 0 | 0 | 0 | yes | 0.00937 |
| binding-S2 | plain_lora | 14 | 14 | 0 | 0 | 0 | yes | 0.02070 |
| solo-S4 | svd_lora | 17 | 17 | 0 | 0 | 0 | yes | 0.16045 |
| solo-S4 | plain_lora | 15 | 15 | 0 | 0 | 0 | yes | 0.02041 |
| binding-S4 | svd_lora | 16 | 16 | 0 | 0 | 0 | yes | 0.01003 |
| binding-S4 | plain_lora | 13 | 12 | 0 | 1 | 0 | no | 0.05058 |
| binding-S1 | svd_lora | 16 | 16 | 0 | 0 | 0 | yes | 0.09377 |
| binding-S1 | plain_lora | 17 | 18 | 1 | 0 | 1 | yes | 0.06496 |

### Unrelated controls

Correct / newly broken relative to Q16 on the same 16 public questions. Repetition across groups adds no independent controls.

| Method | solo-S2 | binding-S2 | solo-S4 | binding-S4 | binding-S1 |
|---|---:|---:|---:|---:|---:|
| q16 | 15 / 0 | 15 / 0 | 15 / 0 | 15 / 0 | 15 / 0 |
| svd_lora | 14 / 1 | 8 / 7 | 12 / 3 | 11 / 4 | 10 / 5 |
| plain_lora | 15 / 0 | 15 / 0 | 15 / 0 | 15 / 0 | 15 / 0 |
| walsh512 | 15 / 0 | 15 / 0 | 15 / 0 | 15 / 0 | 15 / 0 |
| int8_svd | 14 / 1 | 8 / 7 | 12 / 3 | 12 / 3 | 10 / 5 |
| int8_plain | 15 / 0 | 15 / 0 | 15 / 0 | 15 / 0 | 15 / 0 |

## CPU resources

Each fit has a separate launch. Preparation includes building the prefix cache. Rescoring is shown separately. Model loading and validation belong to wall time. Backward includes the corresponding forward pass. The preparation cost of I801 includes its separate source adapter fit, reported with the two LoRA controls. RSS includes mapped weights. Values below are in seconds unless indicated.

| Group | Bytes | Preparation | Rescore | Backward | Encode and change | Wall | Cache MiB | Peak GiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| solo-S2 | 512 | 1816.81 | 36.53 | 1814.09 | 0.79 | 2154.99 | 55.88 | 29.64 |
| binding-S2 | 512 | 2023.26 | 40.81 | 2021.38 | 0.75 | 2391.88 | 62.11 | 29.44 |
| solo-S4 | 512 | 1524.81 | 31.09 | 1523.22 | 0.66 | 1844.46 | 47.06 | 29.75 |
| binding-S4 | 512 | 1840.06 | 37.06 | 1838.39 | 0.65 | 2195.55 | 56.58 | 29.42 |
| binding-S1 | 512 | 1894.59 | 38.26 | 1892.83 | 0.69 | 2247.49 | 58.22 | 29.71 |

Each installation and inverse includes signed overflow preflight, commit, SHA-256 and verification of the float view. Displacement is relative Frobenius movement in percent. Evaluation is the entire 32-item batch. These are single CPU timings, separate from the earlier projection-only GPU switches.

| Group | Arm | Changed | L17 % | L23 % | Install ms | Undo ms | Base s | Edited s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| solo-S2 | walsh512 | 14145337 | 11.0781 | 10.5032 | 53.52 | 62.23 | 26.98 | 27.21 |
| solo-S2 | int8_svd | 14126053 | 6.5388 | 4.9948 | 57.66 | 58.35 | 26.98 | 26.93 |
| solo-S2 | int8_plain | 13860212 | 1.1491 | 1.2286 | 56.37 | 58.65 | 26.98 | 26.91 |
| binding-S2 | walsh512 | 14141983 | 11.0741 | 10.5040 | 53.65 | 54.76 | 31.08 | 31.12 |
| binding-S2 | int8_svd | 14117856 | 5.7494 | 4.4941 | 56.30 | 57.70 | 31.08 | 31.68 |
| binding-S2 | int8_plain | 13812939 | 1.0450 | 1.1724 | 58.62 | 56.97 | 31.08 | 31.18 |
| solo-S4 | walsh512 | 14133385 | 11.0739 | 10.5000 | 53.59 | 52.50 | 26.35 | 26.24 |
| solo-S4 | int8_svd | 14122267 | 7.0184 | 4.9337 | 63.27 | 61.28 | 26.35 | 26.49 |
| solo-S4 | int8_plain | 13785525 | 0.9689 | 0.9982 | 61.88 | 59.08 | 26.35 | 26.34 |
| binding-S4 | walsh512 | 14138470 | 11.0797 | 10.5012 | 57.04 | 52.93 | 29.89 | 29.70 |
| binding-S4 | int8_svd | 14117964 | 6.3149 | 5.1395 | 59.51 | 63.36 | 29.89 | 30.06 |
| binding-S4 | int8_plain | 13838948 | 0.9838 | 1.0096 | 56.20 | 56.41 | 29.89 | 29.65 |
| binding-S1 | walsh512 | 14138547 | 8.2818 | 8.0763 | 54.05 | 54.68 | 29.70 | 29.33 |
| binding-S1 | int8_svd | 14128892 | 7.7518 | 5.9034 | 57.49 | 56.54 | 29.70 | 29.38 |
| binding-S1 | int8_plain | 13759036 | 0.9825 | 0.7146 | 58.21 | 62.09 | 29.70 | 29.41 |

The conversion run evaluated each source adapter immediately before its own conversion in the same process. Read includes verification of the factor file. The conversion is charged in addition to fitting, writing the file and installing it. Raw execution times are a single ordered observation per group.

| Group | Source adapter | Read ms | Conversion ms | Source s | Merged s |
|---|---:|---:|---:|---:|---:|
| solo-S2 | svd_lora | 0.38 | 0.67 | 26.84 | 26.93 |
| solo-S2 | plain_lora | 0.34 | 0.63 | 26.97 | 26.91 |
| binding-S2 | svd_lora | 0.39 | 0.79 | 31.23 | 31.68 |
| binding-S2 | plain_lora | 0.35 | 0.62 | 31.27 | 31.18 |
| solo-S4 | svd_lora | 0.34 | 0.68 | 26.39 | 26.49 |
| solo-S4 | plain_lora | 0.35 | 0.65 | 26.26 | 26.34 |
| binding-S4 | svd_lora | 0.39 | 0.71 | 29.52 | 30.06 |
| binding-S4 | plain_lora | 0.35 | 0.61 | 30.25 | 29.65 |
| binding-S1 | svd_lora | 0.36 | 0.69 | 29.29 | 29.38 |
| binding-S1 | plain_lora | 0.35 | 0.64 | 29.20 | 29.41 |

Each replay checks exact validation and retention logits and both starting lattice hashes. A separate 12-transition stack checks six distinct states including out-of-order removal, finishing with the original hashes and margins. This measures restoration only. The two sites use 28,311,552 bytes of codes, 18,432 bytes of scales and 56,623,104 bytes of float computation views. The procedure writes no additional clean backup of the two weight matrices.
