# Necessary and sufficient total real ranks

Four new sites per release. A 4-bit rank component occupies 2,688 bytes before metadata. With 87,040 bytes the comparator can buy 32 at most. The real oracle here gets arbitrary precision and sees the measurement inputs. The two methods supply separate error limits. Each control was chosen with knowledge of its own transfer errors. A smaller required rank means a less demanding target.

The weight and response columns give individual lower bounds. Joint is a lower–upper interval, or the exact minimum if both ends meet. The rounded column gives only a necessary rank before rounding. A value no larger than 32 in that column leaves the rounded competitor unresolved.

| Release | Method | Weight | Response | Joint | Rounded ≥ |
|---|---|---:|---:|---:|---:|
| sergiogmn/Inkling-2-Mini-Cyber-LoRA | twist | 30 | 5 | 30 | 27 |
| sergiogmn/Inkling-2-Mini-Cyber-LoRA | byte4 | 15 | 6 | 15 | 13 |
| AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA | twist | 32 | 4 | 32 | 28 |
| AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA | byte4 | 15 | 4 | 15 | 13 |
| harness-hub/Inkling-2-Mini-pi-adapted | twist | 36 | 4 | 36 | 21 |
| harness-hub/Inkling-2-Mini-pi-adapted | response | 37 | 4 | 37 | 21 |
| harness-hub/Inkling-2-Mini-codex-adapted | twist | 36 | 4 | 36 | 26 |
| harness-hub/Inkling-2-Mini-codex-adapted | response | 37 | 4 | 37 | 26 |
| harness-hub/Inkling-2-Mini-opencode-adapted | twist | 36 | 4 | 36 | 24 |
| harness-hub/Inkling-2-Mini-opencode-adapted | permute | 36 | 4 | 36 | 24 |
| Chris0105/Inkling-2-Mini-AntiLoop-LoRA | twist | 34 | 4 | 34 | 18 |
| Chris0105/Inkling-2-Mini-AntiLoop-LoRA | byte4 | 16 | 5 | 16 | 9 |
| Asilarkness/blender-agent-inkling2-mini-lora-v2 | twist | 33 | 5 | 33–34 | 29 |
| Asilarkness/blender-agent-inkling2-mini-lora-v2 | hadamard | 34 | 6 | 34 | 29 |
| nielsr/inkling-2-mini-url-agent-grpo-lora | twist | 38 | 4 | 38 | 21 |
| nielsr/inkling-2-mini-url-agent-grpo-lora | permute | 38 | 4 | 38 | 21 |
| Episte/inkling2-mini-kernel-nullspace | twist | 26 | 4 | 26 | 24 |
| Episte/inkling2-mini-kernel-nullspace | response | 26 | 4 | 26 | 24 |

| Method | Exact minima | Exclude 32 | Feasible at 32 | Exclude 32 with rounding |
|---|---:|---:|---:|---:|
| selected | 8 | 6 | 3 | 0 |
| control | 9 | 5 | 4 | 0 |

## Achievable allocations and stronger assumptions

For each upper witness, these ranks suffice at layers 5, 12, 15 and 21 respectively. The original published rank supplies a trivial fallback per layer. Bounds use a continuous ideal response with no change to the observed inputs. Achievability of an exact real rank does not show a four-bit realization, or that unobserved activations would follow that response.

| Release | Method | L5 | L12 | L15 | L21 | Cost of the calculation for both methods (s) |
|---|---|---:|---:|---:|---:|---:|
| sergiogmn/Inkling-2-Mini-Cyber-LoRA | twist | 9 | 7 | 10 | 4 | 0.10 |
| sergiogmn/Inkling-2-Mini-Cyber-LoRA | byte4 | 4 | 4 | 5 | 2 | – |
| AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA | twist | 9 | 4 | 10 | 9 | 0.11 |
| AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA | byte4 | 3 | 2 | 4 | 6 | – |
| harness-hub/Inkling-2-Mini-pi-adapted | twist | 12 | 7 | 11 | 6 | 0.56 |
| harness-hub/Inkling-2-Mini-pi-adapted | response | 13 | 7 | 11 | 6 | – |
| harness-hub/Inkling-2-Mini-codex-adapted | twist | 12 | 9 | 11 | 4 | 0.64 |
| harness-hub/Inkling-2-Mini-codex-adapted | response | 13 | 9 | 11 | 4 | – |
| harness-hub/Inkling-2-Mini-opencode-adapted | twist | 12 | 8 | 11 | 5 | 0.55 |
| harness-hub/Inkling-2-Mini-opencode-adapted | permute | 12 | 8 | 11 | 5 | – |
| Chris0105/Inkling-2-Mini-AntiLoop-LoRA | twist | 10 | 7 | 9 | 8 | 0.56 |
| Chris0105/Inkling-2-Mini-AntiLoop-LoRA | byte4 | 4 | 3 | 5 | 4 | – |
| Asilarkness/blender-agent-inkling2-mini-lora-v2 | twist | 11 | 8 | 12 | 3 | 0.73 |
| Asilarkness/blender-agent-inkling2-mini-lora-v2 | hadamard | 11 | 8 | 12 | 3 | – |
| nielsr/inkling-2-mini-url-agent-grpo-lora | twist | 11 | 7 | 11 | 9 | 5.15 |
| nielsr/inkling-2-mini-url-agent-grpo-lora | permute | 11 | 7 | 11 | 9 | – |
| Episte/inkling2-mini-kernel-nullspace | twist | 4 | 6 | 7 | 9 | 0.11 |
| Episte/inkling2-mini-kernel-nullspace | response | 4 | 6 | 7 | 9 | – |

Total 517.6 seconds, including 95.4 for startup, 261.2 for pinned data, 114.7 for re-fitting, 37.5 for exact energies and 8.5 for rank calculations. Peak worker RSS was 723,894,272 in native units (darwin, bytes on macOS). The independent replay is separate. No model calls beyond the earlier activation study.
