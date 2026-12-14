# Do the public factors actually change the matrices?

The independent NumPy reader verified 487,990,336 bytes across nine public safetensors files. Of 940 target matrices, 940 have nonzero updates. A matrix is counted once even if its layer is used three times per request.

The percentages give the fraction of squared update norm retained by independently choosing the best low-rank approximation at each matrix. The same rank budget is applied at every matrix. No task score enters the calculation.

| Published revision | Declared rank | Numerical range | Nonzero | Rank 1 | Rank 4 | Rank 8 | Rank 16 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [sergiogmn/Inkling-2-Mini-Cyber-LoRA](https://huggingface.co/sergiogmn/Inkling-2-Mini-Cyber-LoRA/tree/b16b94397a8a44ba65c8695568fcac12e81ca1df) | 16 | 16–16 | 20/20 | 79.93% | 92.89% | 96.97% | 100.00% |
| [AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA](https://huggingface.co/AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA/tree/9abe79568bf21dd60ca23ee98b8007c7b766fddc) | 16 | 16–16 | 96/96 | 64.67% | 83.63% | 92.67% | 100.00% |
| [harness-hub/Inkling-2-Mini-pi-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-pi-adapted/tree/4e7750385d9ca0354f6dcdfb0cd58e1ffb30e68c) | 32 | 32–32 | 96/96 | 33.96% | 52.24% | 66.35% | 83.55% |
| [harness-hub/Inkling-2-Mini-codex-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-codex-adapted/tree/a82c463b5c7715d35baed9a9d58b155756c84ef5) | 32 | 32–32 | 96/96 | 29.65% | 48.63% | 63.60% | 82.17% |
| [harness-hub/Inkling-2-Mini-opencode-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-opencode-adapted/tree/4e3d1b47c9de6dca6c61583ab0d44fe9a92cce92) | 32 | 32–32 | 96/96 | 29.49% | 48.50% | 63.46% | 82.11% |
| [Chris0105/Inkling-2-Mini-AntiLoop-LoRA](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee) | 32 | 32–32 | 120/120 | 51.87% | 71.08% | 80.86% | 91.06% |
| [Asilarkness/blender-agent-inkling2-mini-lora-v2](https://huggingface.co/Asilarkness/blender-agent-inkling2-mini-lora-v2/tree/6bc6e63e661295e5d325b05b79d2572121488f6e) | 32 | 24–32 | 176/176 | 33.73% | 52.83% | 66.85% | 83.80% |
| [nielsr/inkling-2-mini-url-agent-grpo-lora](https://huggingface.co/nielsr/inkling-2-mini-url-agent-grpo-lora/tree/a37ef199ad5fd504b62ffda29deac8dfafd1acbd) | 64 | 64–64 | 120/120 | 27.52% | 42.97% | 54.47% | 69.12% |
| [Episte/inkling2-mini-kernel-nullspace](https://huggingface.co/Episte/inkling2-mini-kernel-nullspace/tree/c88bcd84cf8c322eb48e4c0bc0952c8a8260ba07) | 16 | 16–16 | 120/120 | 62.00% | 85.93% | 94.19% | 100.00% |

For each site, write the two thin QR decompositions as $B=Q_B R_B$ and $A^T=Q_A R_A$. The nonzero singular values of the update equal those of $(\alpha/r) R_B R_A^T$ because the outer factors preserve length. Numerical rank here counts singular values strictly above one millionth of the largest at that site. The reported range runs from the minimum to maximum over sites.

A strong concentration in a few directions need not imply that reducing rank preserves task decisions. [The model test](PLAN.md) uses the complete declared ranks. Funding and Prime have unsupported expert targets and were excluded before any factor download. See the [pinned header inventory](../peft_check/README.md).
