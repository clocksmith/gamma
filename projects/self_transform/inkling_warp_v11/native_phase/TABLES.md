# Preserving a native half-precision merge

The initial words are the actual BF16 checkpoint values after conversion to binary16. The reference adds each full factor product in binary64 and rounds once to binary16. All deployment changes below are counted against that ordinary sum. Reversal is checked against the original binary16 words, including signed zeros.

The external index preserves every ordinary word. Scalar uses the earlier order-preserving map. Single enumerates individual last-bit changes. Straight uses one predetermined pair for each rank bit. Pairs enumerates subsets of those disjoint pairs. Phase permits every pairing within the same 15-bit bin. The latter three preserve each row histogram. Each quarter turn is exactly an exchange of two values. Fewer changes and smaller distances are preferable.

## The nine published adapters

Across 18 matrices and 127,401,984 words, subtraction missed 851,611 originals. Snapping the unrounded difference to the nearest eligible source missed 12,988. There were 22,904 ambiguous words across 10,858 rows. Their indexes use 30,221 bits, 3,785 bytes packed across rows with final padding in each matrix, or 11,268 bytes with separate row padding. The internal methods use zero additional recovery bytes outside the active array. Their encoding of discarded information inside the words is a real cost.

The conditional minimum number of turns using only positions with a unique source equals the all-position lower bound on 10,857/10,858 ambiguous rows. Across all capable rows the total gap is 1 turn. The largest per-row worst-case cost among capable rows is 3 turns. There were 0 rows without capacity for this representation.

| Arm | Undos | Words changed | Rows with different histogram | Update error | Distance from ordinary | Install ms | Undo ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| external | 18 | 0 | 0 | 3.18896% | 0.00000% | 533.3 | 717.0 |
| scalar | 18 | 1,833,866 | 41,472 | 3.86756% | 2.25000% | 534.5 | 662.1 |
| single | 18 | 7,986 | 7,910 | 3.18896% | 0.00688% | 536.0 | 720.0 |
| straight | 18 | 30,300 | 0 | 3.18898% | 0.01236% | 599.2 | 815.6 |
| pairs | 18 | 16,358 | 0 | 3.18908% | 0.02730% | 600.0 | 815.1 |
| phase | 18 | 16,208 | 0 | 3.18908% | 0.02790% | 819.4 | 1066.0 |

Deployment test True. Modified-word comparison False. Conditional minimum test True.

## The two local training procedures

Across 8 matrices and 56,623,104 words, subtraction missed 1,822,838 originals. Snapping the unrounded difference to the nearest eligible source missed 74,713. There were 115,348 ambiguous words across 14,468 rows. Their indexes use 203,953 bits, 25,498 bytes packed across rows with final padding in each matrix, or 32,871 bytes with separate row padding. The internal methods use zero additional recovery bytes outside the active array. Their encoding of discarded information inside the words is a real cost.

The conditional minimum number of turns using only positions with a unique source equals the all-position lower bound on 14,441/14,468 ambiguous rows. Across all capable rows the total gap is 27 turns. The largest per-row worst-case cost among capable rows is 21 turns. There were 0 rows without capacity for this representation.

| Arm | Undos | Words changed | Rows with different histogram | Update error | Distance from ordinary | Install ms | Undo ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| external | 8 | 0 | 0 | 0.48550% | 0.00000% | 192.4 | 384.0 |
| scalar | 8 | 3,116,064 | 18,432 | 18.48297% | 18.47731% | 185.2 | 313.1 |
| single | 8 | 24,305 | 13,300 | 0.48571% | 0.01421% | 261.2 | 461.0 |
| straight | 8 | 201,956 | 0 | 0.48576% | 0.01601% | 589.2 | 836.4 |
| pairs | 8 | 63,094 | 0 | 0.48678% | 0.03545% | 592.4 | 827.8 |
| phase | 8 | 59,934 | 0 | 0.48665% | 0.03349% | 1010.4 | 1319.5 |

Deployment test True. Modified-word comparison True. Conditional minimum test True.

Error is relative to the unrounded update. Disturbance is the physical norm of changes from the binary16 reference divided by the norm of the same update. Each cohort uses pooled squared errors and energies. Medians are for each full matrix on one CPU thread and include state and factor checks, a preflight, a commit and verification. External includes writing and decoding the side stream. An arm with rejected entries reports times and distances for accepted matrices only and cannot earn a comparison on the cohort.

## Per-projection results

| Site and source | Rank | Factor B | Packed B | Max origins | Sharp / ambiguous | Snap failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [17-solo-S2-plain_lora](measured/17-solo-S2-plain_lora.json) | 4 | 86,016 | 651 | 16 | [1488/1488](measured/17-solo-S2-plain_lora.jsonl.gz) | 2,226 |
| [23-solo-S2-plain_lora](measured/23-solo-S2-plain_lora.json) | 4 | 86,016 | 687 | 16 | [1349/1349](measured/23-solo-S2-plain_lora.jsonl.gz) | 2,296 |
| [17-solo-S2-svd_lora](measured/17-solo-S2-svd_lora.json) | 4 | 86,016 | 6,421 | 188 | [2295/2303](measured/17-solo-S2-svd_lora.jsonl.gz) | 18,262 |
| [23-solo-S2-svd_lora](measured/23-solo-S2-svd_lora.json) | 4 | 86,016 | 5,157 | 129 | [2299/2301](measured/23-solo-S2-svd_lora.jsonl.gz) | 15,014 |
| [17-solo-S4-plain_lora](measured/17-solo-S4-plain_lora.json) | 4 | 86,016 | 482 | 9 | [1359/1359](measured/17-solo-S4-plain_lora.jsonl.gz) | 1,666 |
| [23-solo-S4-plain_lora](measured/23-solo-S4-plain_lora.json) | 4 | 86,016 | 458 | 16 | [1061/1062](measured/23-solo-S4-plain_lora.jsonl.gz) | 1,564 |
| [17-solo-S4-svd_lora](measured/17-solo-S4-svd_lora.json) | 4 | 86,016 | 6,741 | 257 | [2296/2304](measured/17-solo-S4-svd_lora.jsonl.gz) | 19,294 |
| [23-solo-S4-svd_lora](measured/23-solo-S4-svd_lora.json) | 4 | 86,016 | 4,901 | 129 | [2294/2302](measured/23-solo-S4-svd_lora.jsonl.gz) | 14,391 |
| [17-public-01](measured/17-public-01.json) | 16 | 344,064 | 474 | 16 | [1372/1372](measured/17-public-01.jsonl.gz) | 1,654 |
| [23-public-01](measured/23-public-01.json) | 16 | 344,064 | 582 | 16 | [1343/1344](measured/23-public-01.jsonl.gz) | 1,988 |
| [17-public-02](measured/17-public-02.json) | 16 | 344,064 | 325 | 8 | [1234/1234](measured/17-public-02.jsonl.gz) | 1,205 |
| [23-public-02](measured/23-public-02.json) | 16 | 344,064 | 537 | 9 | [1483/1483](measured/23-public-02.jsonl.gz) | 1,774 |
| [17-public-03](measured/17-public-03.json) | 32 | 688,128 | 5 | 2 | [32/32](measured/17-public-03.jsonl.gz) | 15 |
| [23-public-03](measured/23-public-03.json) | 32 | 688,128 | 6 | 2 | [40/40](measured/23-public-03.jsonl.gz) | 16 |
| [17-public-04](measured/17-public-04.json) | 32 | 688,128 | 11 | 4 | [79/79](measured/17-public-04.jsonl.gz) | 40 |
| [23-public-04](measured/23-public-04.json) | 32 | 688,128 | 10 | 2 | [72/72](measured/23-public-04.jsonl.gz) | 34 |
| [17-public-05](measured/17-public-05.json) | 32 | 688,128 | 5 | 2 | [38/38](measured/17-public-05.jsonl.gz) | 26 |
| [23-public-05](measured/23-public-05.json) | 32 | 688,128 | 11 | 4 | [75/75](measured/23-public-05.jsonl.gz) | 39 |
| [17-public-06](measured/17-public-06.json) | 32 | 688,128 | 15 | 2 | [103/103](measured/17-public-06.jsonl.gz) | 66 |
| [23-public-06](measured/23-public-06.json) | 32 | 688,128 | 18 | 4 | [124/124](measured/23-public-06.jsonl.gz) | 61 |
| [17-public-07](measured/17-public-07.json) | 32 | 688,128 | 152 | 8 | [806/806](measured/17-public-07.jsonl.gz) | 580 |
| [23-public-07](measured/23-public-07.json) | 32 | 688,128 | 222 | 16 | [775/775](measured/23-public-07.jsonl.gz) | 780 |
| [17-public-08](measured/17-public-08.json) | 64 | 1,376,256 | 4 | 2 | [31/31](measured/17-public-08.jsonl.gz) | 21 |
| [23-public-08](measured/23-public-08.json) | 64 | 1,376,256 | 5 | 2 | [34/34](measured/23-public-08.jsonl.gz) | 13 |
| [17-public-09](measured/17-public-09.json) | 16 | 344,064 | 378 | 9 | [1251/1251](measured/17-public-09.jsonl.gz) | 1,338 |
| [23-public-09](measured/23-public-09.json) | 16 | 344,064 | 1,025 | 16 | [1965/1965](measured/23-public-09.jsonl.gz) | 3,338 |

Count of words that differ from an ordinary native sum.

| Site and source | external | scalar | single | straight | pairs | phase |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [17-solo-S2-plain_lora](measured/17-solo-S2-plain_lora.json) | 0 | 152,166 | 1,198 | 5,236 | 2,468 | 2,446 |
| [23-solo-S2-plain_lora](measured/23-solo-S2-plain_lora.json) | 0 | 160,639 | 1,128 | 5,438 | 2,354 | 2,336 |
| [17-solo-S2-svd_lora](measured/17-solo-S2-svd_lora.json) | 0 | 682,593 | 5,508 | 50,754 | 15,010 | 14,144 |
| [23-solo-S2-svd_lora](measured/23-solo-S2-svd_lora.json) | 0 | 583,526 | 4,510 | 40,984 | 12,120 | 11,424 |
| [17-solo-S4-plain_lora](measured/17-solo-S4-plain_lora.json) | 0 | 133,119 | 1,030 | 3,856 | 2,098 | 2,090 |
| [23-solo-S4-plain_lora](measured/23-solo-S4-plain_lora.json) | 0 | 134,443 | 800 | 3,572 | 1,664 | 1,644 |
| [17-solo-S4-svd_lora](measured/17-solo-S4-svd_lora.json) | 0 | 717,677 | 5,790 | 53,434 | 15,902 | 14,946 |
| [23-solo-S4-svd_lora](measured/23-solo-S4-svd_lora.json) | 0 | 551,901 | 4,341 | 38,682 | 11,478 | 10,904 |
| [17-public-01](measured/17-public-01.json) | 0 | 132,629 | 1,022 | 3,882 | 2,090 | 2,072 |
| [23-public-01](measured/23-public-01.json) | 0 | 146,824 | 1,067 | 4,694 | 2,218 | 2,176 |
| [17-public-02](measured/17-public-02.json) | 0 | 115,262 | 865 | 2,658 | 1,736 | 1,730 |
| [23-public-02](measured/23-public-02.json) | 0 | 142,265 | 1,120 | 4,256 | 2,282 | 2,270 |
| [17-public-03](measured/17-public-03.json) | 0 | 76,164 | 14 | 30 | 28 | 28 |
| [23-public-03](measured/23-public-03.json) | 0 | 77,991 | 24 | 48 | 48 | 48 |
| [17-public-04](measured/17-public-04.json) | 0 | 77,099 | 41 | 86 | 82 | 82 |
| [23-public-04](measured/23-public-04.json) | 0 | 78,848 | 41 | 88 | 82 | 82 |
| [17-public-05](measured/17-public-05.json) | 0 | 75,763 | 15 | 32 | 30 | 30 |
| [23-public-05](measured/23-public-05.json) | 0 | 79,266 | 46 | 100 | 92 | 92 |
| [17-public-06](measured/17-public-06.json) | 0 | 77,326 | 54 | 114 | 108 | 108 |
| [23-public-06](measured/23-public-06.json) | 0 | 80,175 | 75 | 162 | 150 | 150 |
| [17-public-07](measured/17-public-07.json) | 0 | 94,298 | 496 | 1,250 | 992 | 992 |
| [23-public-07](measured/23-public-07.json) | 0 | 105,395 | 560 | 1,828 | 1,130 | 1,128 |
| [17-public-08](measured/17-public-08.json) | 0 | 75,787 | 10 | 20 | 20 | 20 |
| [23-public-08](measured/23-public-08.json) | 0 | 77,814 | 20 | 40 | 40 | 40 |
| [17-public-09](measured/17-public-09.json) | 0 | 121,948 | 849 | 2,878 | 1,712 | 1,708 |
| [23-public-09](measured/23-public-09.json) | 0 | 199,012 | 1,667 | 8,134 | 3,518 | 3,452 |

Physical error relative to the unrounded adapter change.

| Site and source | external | scalar | single | straight | pairs | phase |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [17-solo-S2-plain_lora](measured/17-solo-S2-plain_lora.json) | 1.80400% | 2.85586% | 1.80401% | 1.80405% | 1.80428% | 1.80422% |
| [23-solo-S2-plain_lora](measured/23-solo-S2-plain_lora.json) | 1.68514% | 3.17966% | 1.68516% | 1.68519% | 1.68552% | 1.68544% |
| [17-solo-S2-svd_lora](measured/17-solo-S2-svd_lora.json) | 0.31810% | 20.73488% | 0.31839% | 0.31852% | 0.32005% | 0.31982% |
| [23-solo-S2-svd_lora](measured/23-solo-S2-svd_lora.json) | 0.41526% | 15.35359% | 0.41557% | 0.41557% | 0.41700% | 0.41682% |
| [17-solo-S4-plain_lora](measured/17-solo-S4-plain_lora.json) | 2.13984% | 2.88402% | 2.13986% | 2.13988% | 2.14002% | 2.13998% |
| [23-solo-S4-plain_lora](measured/23-solo-S4-plain_lora.json) | 2.07086% | 3.24724% | 2.07086% | 2.07090% | 2.07107% | 2.07105% |
| [17-solo-S4-svd_lora](measured/17-solo-S4-svd_lora.json) | 0.29638% | 19.53498% | 0.29671% | 0.29683% | 0.29832% | 0.29815% |
| [23-solo-S4-svd_lora](measured/23-solo-S4-svd_lora.json) | 0.42071% | 16.70955% | 0.42096% | 0.42099% | 0.42223% | 0.42213% |
| [17-public-01](measured/17-public-01.json) | 2.17592% | 2.93750% | 2.17592% | 2.17595% | 2.17604% | 2.17608% |
| [23-public-01](measured/23-public-01.json) | 1.93288% | 3.11316% | 1.93289% | 1.93292% | 1.93314% | 1.93319% |
| [17-public-02](measured/17-public-02.json) | 2.75780% | 2.98877% | 2.75780% | 2.75783% | 2.75786% | 2.75787% |
| [23-public-02](measured/23-public-02.json) | 2.12290% | 2.78971% | 2.12291% | 2.12294% | 2.12309% | 2.12310% |
| [17-public-03](measured/17-public-03.json) | 11.03650% | 11.03744% | 11.03650% | 11.03650% | 11.03650% | 11.03650% |
| [23-public-03](measured/23-public-03.json) | 10.81229% | 10.81371% | 10.81229% | 10.81229% | 10.81229% | 10.81229% |
| [17-public-04](measured/17-public-04.json) | 8.45195% | 8.45421% | 8.45195% | 8.45195% | 8.45195% | 8.45195% |
| [23-public-04](measured/23-public-04.json) | 9.25549% | 9.25801% | 9.25549% | 9.25549% | 9.25549% | 9.25549% |
| [17-public-05](measured/17-public-05.json) | 9.52267% | 9.52354% | 9.52267% | 9.52267% | 9.52267% | 9.52267% |
| [23-public-05](measured/23-public-05.json) | 9.33773% | 9.34059% | 9.33773% | 9.33774% | 9.33774% | 9.33774% |
| [17-public-06](measured/17-public-06.json) | 7.75848% | 7.76132% | 7.75848% | 7.75848% | 7.75848% | 7.75848% |
| [23-public-06](measured/23-public-06.json) | 8.09769% | 8.10240% | 8.09769% | 8.09769% | 8.09769% | 8.09769% |
| [17-public-07](measured/17-public-07.json) | 3.95630% | 4.01301% | 3.95630% | 3.95632% | 3.95632% | 3.95632% |
| [23-public-07](measured/23-public-07.json) | 3.23335% | 3.70074% | 3.23335% | 3.23337% | 3.23342% | 3.23341% |
| [17-public-08](measured/17-public-08.json) | 10.21733% | 10.21804% | 10.21733% | 10.21733% | 10.21733% | 10.21733% |
| [23-public-08](measured/23-public-08.json) | 10.66556% | 10.66645% | 10.66556% | 10.66556% | 10.66556% | 10.66556% |
| [17-public-09](measured/17-public-09.json) | 2.45023% | 2.99628% | 2.45024% | 2.45026% | 2.45035% | 2.45032% |
| [23-public-09](measured/23-public-09.json) | 1.42302% | 3.27801% | 1.42306% | 1.42309% | 1.42345% | 1.42344% |

## Public identities and cost

| Release | Pinned revision | Rank |
| --- | ---: | ---: |
| public-01 | [sergiogmn/Inkling-2-Mini-Cyber-LoRA](https://huggingface.co/sergiogmn/Inkling-2-Mini-Cyber-LoRA/tree/b16b94397a8a44ba65c8695568fcac12e81ca1df) | 16 |
| public-02 | [AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA](https://huggingface.co/AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA/tree/9abe79568bf21dd60ca23ee98b8007c7b766fddc) | 16 |
| public-03 | [harness-hub/Inkling-2-Mini-pi-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-pi-adapted/tree/4e7750385d9ca0354f6dcdfb0cd58e1ffb30e68c) | 32 |
| public-04 | [harness-hub/Inkling-2-Mini-codex-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-codex-adapted/tree/a82c463b5c7715d35baed9a9d58b155756c84ef5) | 32 |
| public-05 | [harness-hub/Inkling-2-Mini-opencode-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-opencode-adapted/tree/4e3d1b47c9de6dca6c61583ab0d44fe9a92cce92) | 32 |
| public-06 | [Chris0105/Inkling-2-Mini-AntiLoop-LoRA](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee) | 32 |
| public-07 | [Asilarkness/blender-agent-inkling2-mini-lora-v2](https://huggingface.co/Asilarkness/blender-agent-inkling2-mini-lora-v2/tree/6bc6e63e661295e5d325b05b79d2572121488f6e) | 32 |
| public-08 | [nielsr/inkling-2-mini-url-agent-grpo-lora](https://huggingface.co/nielsr/inkling-2-mini-url-agent-grpo-lora/tree/a37ef199ad5fd504b62ffda29deac8dfafd1acbd) | 64 |
| public-09 | [Episte/inkling2-mini-kernel-nullspace](https://huggingface.co/Episte/inkling2-mini-kernel-nullspace/tree/c88bcd84cf8c322eb48e4c0bc0952c8a8260ba07) | 16 |

Measured wall time 545.50 seconds including 266.89 seconds for source acquisition and 52.37 for separate audits. Peak process RSS 570,671,104 in native units on darwin (bytes on macOS). This includes the fitter inputs, public factors and verifier. Each live matrix uses 14,155,776 bytes. The reconstructed factors occupy 86,016 to 1,376,256 bytes. The source alphabet uses 17,408 bytes. The 64-row shift tile uses 1,572,864 bytes. A full inspection tile has four 393,216-byte arrays and a 196,608-byte mask. Restore, arithmetic intermediates, sorting, proofs and the counting algorithm need further workspace. The SHA-256 receipts identify starting weights, factors and active states. They contain no recoverable vector of original words. Files containing class counts are audit material and never enter inversion.
