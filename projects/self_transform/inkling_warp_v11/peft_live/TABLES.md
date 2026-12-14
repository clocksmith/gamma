# Public LoRAs in the CPU reference

The run tested **9** complete adapters on one checkpoint, verified **487,990,336** file bytes and checked **18** inverse transitions. The adapter overlays cover 940 matrices counting the same location again for a different specialist. The union has 176 separate projection matrices.

## Output agreement with the unmerged adapter

Each cell gives **unrestricted next-token winners / forced YES-or-NO choices** that agreed, each out of 16. Use the same sixteen neutral questions throughout. The compressed column performs two unmerged matrix products. Both merge columns change live weight codes in place. A disagreement can improve or harm accuracy.

| Source | Matrices | Uses per forward | Direct merge | Int8 unmerged | Int8 merge |
|---|---:|---:|---:|---:|---:|
| [sergiogmn](https://huggingface.co/sergiogmn/Inkling-2-Mini-Cyber-LoRA/tree/b16b94397a8a44ba65c8695568fcac12e81ca1df) | 20 | 44 | 16 / 16 | 16 / 16 | 16 / 16 |
| [Hermes](https://huggingface.co/AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA/tree/9abe79568bf21dd60ca23ee98b8007c7b766fddc) | 96 | 192 | 16 / 16 | 16 / 16 | 16 / 16 |
| [pi](https://huggingface.co/harness-hub/Inkling-2-Mini-pi-adapted/tree/4e7750385d9ca0354f6dcdfb0cd58e1ffb30e68c) | 96 | 192 | 16 / 16 | 16 / 16 | 16 / 16 |
| [Codex](https://huggingface.co/harness-hub/Inkling-2-Mini-codex-adapted/tree/a82c463b5c7715d35baed9a9d58b155756c84ef5) | 96 | 192 | 16 / 16 | 16 / 16 | 16 / 16 |
| [OpenCode](https://huggingface.co/harness-hub/Inkling-2-Mini-opencode-adapted/tree/4e3d1b47c9de6dca6c61583ab0d44fe9a92cce92) | 96 | 192 | 16 / 16 | 16 / 16 | 16 / 16 |
| [AntiLoop](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee) | 120 | 240 | 16 / 16 | 16 / 16 | 16 / 16 |
| [Blender](https://huggingface.co/Asilarkness/blender-agent-inkling2-mini-lora-v2/tree/6bc6e63e661295e5d325b05b79d2572121488f6e) | 176 | 352 | 16 / 16 | 16 / 16 | 16 / 16 |
| [URL](https://huggingface.co/nielsr/inkling-2-mini-url-agent-grpo-lora/tree/a37ef199ad5fd504b62ffda29deac8dfafd1acbd) | 120 | 240 | 16 / 16 | 16 / 16 | 16 / 16 |
| [Kernel](https://huggingface.co/Episte/inkling2-mini-kernel-nullspace/tree/c88bcd84cf8c322eb48e4c0bc0952c8a8260ba07) | 120 | 240 | 16 / 16 | 16 / 16 | 16 / 16 |
| [Funding](https://huggingface.co/cometadata/funding-extraction-inkling-2-mini-grpo-mixed-reward-multiformat-multilingual-peft/tree/8486f80809196b77b47c5f8461ab9c9f8814047f) | excluded | — | — | — | — |
| [Prime](https://huggingface.co/nokeepai/Inkling-2-Mini-Prime-LoRA/tree/1df2448526a5cd37a0eafbb36b29353059186ab2) | excluded | — | — | — | — |

Before adaptation the quantized base maintained 16/16 unrestricted and 16/16 binary choices compared with the original reference. Its maximum logit difference was 3.305055. The final unedited logit digest is 684bc1cff7cc731851aaf64d3b4de7e6c582063ee961913fc20ee74244bef6d4.

## Projection and logit error

Error is measured against the full unmerged factors. Each of the three matrix errors is the norm of the difference in the updates divided by the norm of the published update. The logit columns give RMSE / worst absolute difference over all sixteen 200,058-class outputs. The links below open the raw measurements including each site, full vocabulary hashes, YES/NO scores and winner IDs.

| Result | Direct | Factor compression | Int8 merge | Direct logits | Int8 logits |
|---|---:|---:|---:|---:|---:|
| [sergiogmn](receipts/item-01.json) | 0.9863% | 0.8546% | 1.3049% | 0.050304 / 1.49512 | 0.484382 / 3.58926 |
| [Hermes](receipts/item-02.json) | 1.3536% | 0.7835% | 1.5640% | 0.038731 / 0.62146 | 0.181710 / 1.97990 |
| [pi](receipts/item-03.json) | 5.3250% | 1.0225% | 5.4224% | 0.003712 / 0.07524 | 0.203035 / 3.25006 |
| [Codex](receipts/item-04.json) | 3.8252% | 1.0362% | 3.9631% | 0.042201 / 0.74308 | 0.294059 / 2.21365 |
| [OpenCode](receipts/item-05.json) | 4.1916% | 1.0359% | 4.3177% | 0.348517 / 2.93389 | 0.313030 / 3.00508 |
| [AntiLoop](receipts/item-06.json) | 4.6256% | 0.8545% | 4.7039% | 0.247153 / 3.08386 | 0.041372 / 0.84943 |
| [Blender](receipts/item-07.json) | 1.6013% | 1.0454% | 1.9123% | 0.339896 / 5.08888 | 0.118848 / 2.39868 |
| [URL](receipts/item-08.json) | 4.3057% | 1.0195% | 4.4247% | 0.197381 / 1.98604 | 0.183776 / 1.66175 |
| [Kernel](receipts/item-09.json) | 1.0771% | 0.9731% | 1.4515% | 0.080760 / 1.08720 | 0.168063 / 1.21811 |

## General questions, forced binary accuracy

Native base 15/16. Common Q16 base 15/16. All scores below are descriptive. They cannot establish any adapter's domain utility.

| Adapter | Published | Direct | Compressed | Int8 merge |
|---|---:|---:|---:|---:|
| [sergiogmn](receipts/item-01.json) | 15 | 15 | 15 | 15 |
| [Hermes](receipts/item-02.json) | 15 | 15 | 15 | 15 |
| [pi](receipts/item-03.json) | 15 | 15 | 15 | 15 |
| [Codex](receipts/item-04.json) | 15 | 15 | 15 | 15 |
| [OpenCode](receipts/item-05.json) | 15 | 15 | 15 | 15 |
| [AntiLoop](receipts/item-06.json) | 15 | 15 | 15 | 15 |
| [Blender](receipts/item-07.json) | 15 | 15 | 15 | 15 |
| [URL](receipts/item-08.json) | 15 | 15 | 15 | 15 |
| [Kernel](receipts/item-09.json) | 15 | 15 | 15 | 15 |

## End-to-end transition cost

Seconds per apply / undo on one CPU worker using six threads. Includes preflight, writing and hashing the full union, with decoding on both integer-factor transitions. The initial file read, parse and one-time encoding are separate. One fixed order and one timing per arm give no comparative latency guarantee.

| Adapter | File B | Packet B | Transfer s | Encode s | Direct | Int8 |
|---|---:|---:|---:|---:|---:|---:|
| [sergiogmn](receipts/item-01.json) | 6,887,496 | 1,722,472 | 0.35 | 0.005 | 0.757 / 0.756 | 0.741 / 0.862 |
| [Hermes](receipts/item-02.json) | 26,768,632 | 6,694,728 | 0.67 | 0.028 | 1.230 / 1.238 | 1.216 / 1.183 |
| [pi](receipts/item-03.json) | 53,507,400 | 13,385,544 | 1.04 | 0.030 | 1.342 / 1.356 | 1.358 / 1.309 |
| [Codex](receipts/item-04.json) | 53,507,400 | 13,385,544 | 0.89 | 0.030 | 1.317 / 1.428 | 1.430 / 1.369 |
| [OpenCode](receipts/item-05.json) | 53,507,400 | 13,385,544 | 0.83 | 0.030 | 1.352 / 1.312 | 1.268 / 1.279 |
| [AntiLoop](receipts/item-06.json) | 35,034,048 | 17,518,416 | 0.63 | 0.038 | 1.475 / 1.521 | 1.605 / 1.443 |
| [Blender](receipts/item-07.json) | 87,849,544 | 21,978,504 | 2.02 | 0.051 | 1.764 / 1.760 | 1.738 / 1.582 |
| [URL](receipts/item-08.json) | 140,022,760 | 35,031,888 | 2.78 | 0.089 | 2.664 / 1.803 | 1.759 / 1.812 |
| [Kernel](receipts/item-09.json) | 30,905,656 | 7,729,800 | 0.69 | 0.043 | 1.240 / 1.283 | 1.215 / 1.328 |

Code bytes 1,292,009,472. Static scale bytes 1,047,808. The largest temporary expanded projection is 28,311,552 bytes. A 192-row write tile has at most 589,824 entries per array. Multiple temporary arrays can be live. Peak process RSS including Inkling and measurement work was 20,026,648 KiB. Total wall time including model load, repeated downloads, full digests and all measurements was 659.17 seconds.

## What would distinguish unchanged answers from faithful logits?

For each original unmerged adapter the first two counts compare to the common Q16 base. The remaining columns compare each deployed alternative against that unmerged adapter over all 200,058 classes on each question. The largest absolute difference is over every token and every question.

| Adapter | Same top /16 | Same binary /16 | Max gap, direct | Max gap, int8 unmerged | Max gap, int8 merged |
|---|---:|---:|---:|---:|---:|
| sergiogmn | 16 | 16 | 1.495123 | 1.754337 | 3.589259 |
| Hermes | 16 | 16 | 0.621461 | 1.588705 | 1.979897 |
| pi | 16 | 16 | 0.075244 | 0.025491 | 3.250065 |
| Codex | 16 | 16 | 0.743078 | 1.854369 | 2.213652 |
| OpenCode | 16 | 16 | 2.933886 | 0.505391 | 3.005080 |
| AntiLoop | 16 | 16 | 3.083864 | 0.925110 | 0.849427 |
| Blender | 16 | 16 | 5.088882 | 0.706014 | 2.398684 |
| URL | 16 | 16 | 1.986040 | 1.051800 | 1.661751 |
| Kernel | 16 | 16 | 1.087202 | 1.460714 | 1.218114 |

Among 144 adapter–question combinations, the base and the unmerged adapters made 0 different unrestricted first choices. These are repeated measurements of sixteen questions. Keeping every encoded adapter at once would take 130,832,440 bytes. The CPU runner loaded them in sequence.
