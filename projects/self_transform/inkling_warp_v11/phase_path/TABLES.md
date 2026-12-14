# Compression of published attention updates

Geometric mean over the nine releases after pooling squared errors and target energies within each release across layers 11, 17 and 23. The no-path comparison replays the earlier adaptive phase code with a head turn. Installation and removal include recomputing paths from bytes, two grid checks and preflight. The first installation also charges the separate Frobenius calculation. Timings are CPU medians in milliseconds across projections, not whole-model serving times.

| Function | Relative error | Paths | Coefficient pairs on paths | Median fit s | First install ms | Repeat ms | First undo ms | Max expanded factors B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| earlier | 28.6584% | 0 | 0 | 0.264 | 65.84 | 65.68 | 43.46 | 688,128 |
| fixed | 27.9151% | 551 | 738,432 | 1.317 | 67.10 | 44.79 | 44.81 | 688,128 |
| diagonal | 27.8946% | 571 | 761,856 | 1.328 | 67.53 | 45.10 | 45.14 | 688,128 |
| shared | 27.8956% | 561 | 751,488 | 1.322 | 67.10 | 44.74 | 44.75 | 688,128 |
| free | 27.5914% | 702 | 942,336 | 1.195 | 67.29 | 44.90 | 44.88 | 731,136 |
| phase | 27.8175% | 614 | 820,608 | 1.282 | 67.60 | 45.28 | 45.28 | 688,128 |
| twist | 27.7892% | 651 | 873,216 | 1.271 | 68.32 | 45.93 | 45.95 | 731,136 |
| lift | 27.8373% | 605 | 808,320 | 1.284 | 68.07 | 45.82 | 45.73 | 688,128 |

Benchmark values at the same budget include 35.6735% for rank eight in four bits and 40.6899% for rank four in eight bits. The best alternative is picked separately for each release from all ten earlier methods and the compact controls. It gets access to the scores. The winner among the three proposed maps was fixed by the independent synthetic data.

| Release | Selected error | Best compact control | Error | Ratio | Ratio to free |
|---|---:|---|---:|---:|---:|
| sergiogmn/Inkling-2-Mini-Cyber-LoRA | 12.2564% | diagonal | 12.3022% | 0.99627 | 1.01031 |
| AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA | 13.7279% | shared | 13.7991% | 0.99484 | 1.01208 |
| harness-hub/Inkling-2-Mini-pi-adapted | 39.2888% | diagonal | 39.4299% | 0.99642 | 1.00533 |
| harness-hub/Inkling-2-Mini-codex-adapted | 43.6343% | diagonal | 43.8045% | 0.99611 | 1.00474 |
| harness-hub/Inkling-2-Mini-opencode-adapted | 44.4793% | shared | 44.6239% | 0.99676 | 1.00686 |
| Chris0105/Inkling-2-Mini-AntiLoop-LoRA | 26.1136% | diagonal | 26.1958% | 0.99686 | 1.00585 |
| Asilarkness/blender-agent-inkling2-mini-lora-v2 | 39.3724% | diagonal | 39.4916% | 0.99698 | 1.00695 |
| nielsr/inkling-2-mini-url-agent-grpo-lora | 53.2413% | shared | 53.3498% | 0.99797 | 1.00430 |
| Episte/inkling2-mini-kernel-nullspace | 14.0722% | shared | 14.1260% | 0.99619 | 1.00814 |

| Publisher | Selected / control | Selected / free |
|---|---:|---:|
| Asilarkness | 0.99698 | 1.00695 |
| AtomicChat | 0.99484 | 1.01208 |
| Chris0105 | 0.99686 | 1.00585 |
| Episte | 0.99619 | 1.00814 |
| harness-hub | 0.99643 | 1.00564 |
| nielsr | 0.99797 | 1.00430 |
| sergiogmn | 0.99627 | 1.01031 |

Selected **twist**, margin in 0/7 groups. Across publishers the ratios were 0.99651 against the strongest compact alternatives and 1.00761 against free. Query transfer eligible = False. All 216 programs deployed twice for 432 exact restorations.

Total time 653.2 s including 325.0 s for setup and fetching numeric files and 13.7 s shared decomposition and ordinary coefficient preparation. Peak process RSS 575,488,000 on darwin (bytes on macOS). The reference also keeps teacher changes and fitting arrays. It does not measure minimal application memory.
