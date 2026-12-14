# Published Inkling adapters, header inspection

These records measure structure. No external adapter weights were loaded, scored, merged or timed. Each link pins the root PEFT revision. The accompanying JSON lists every projection, layer index, factor shape, dtype and byte count.

| Adapter | Rank | Payload (B) | Mapped / all matrices | Uses per token | Target bytes at 16 bits | Row scales (B) |
|---|---:|---:|---:|---:|---:|---:|
| [sergiogmn/Inkling-2-Mini-Cyber-LoRA](https://huggingface.co/sergiogmn/Inkling-2-Mini-Cyber-LoRA/tree/b16b94397a8a44ba65c8695568fcac12e81ca1df) | 16 | 6,881,280 | 20 / 20 | 44 | 283,115,520 | 184,320 |
| [AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA](https://huggingface.co/AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA/tree/9abe79568bf21dd60ca23ee98b8007c7b766fddc) | 16 | 26,738,688 | 96 / 96 | 192 | 905,969,664 | 712,704 |
| [harness-hub/Inkling-2-Mini-pi-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-pi-adapted/tree/4e7750385d9ca0354f6dcdfb0cd58e1ffb30e68c) | 32 | 53,477,376 | 96 / 96 | 192 | 905,969,664 | 712,704 |
| [harness-hub/Inkling-2-Mini-codex-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-codex-adapted/tree/a82c463b5c7715d35baed9a9d58b155756c84ef5) | 32 | 53,477,376 | 96 / 96 | 192 | 905,969,664 | 712,704 |
| [harness-hub/Inkling-2-Mini-opencode-adapted](https://huggingface.co/harness-hub/Inkling-2-Mini-opencode-adapted/tree/4e3d1b47c9de6dca6c61583ab0d44fe9a92cce92) | 32 | 53,477,376 | 96 / 96 | 192 | 905,969,664 | 712,704 |
| [Chris0105/Inkling-2-Mini-AntiLoop-LoRA](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee) | 32 | 34,996,224 | 120 / 120 | 240 | 1,245,708,288 | 1,007,616 |
| [Asilarkness/blender-agent-inkling2-mini-lora-v2](https://huggingface.co/Asilarkness/blender-agent-inkling2-mini-lora-v2/tree/6bc6e63e661295e5d325b05b79d2572121488f6e) | 32 | 87,793,664 | 176 / 176 | 352 | 1,292,009,472 | 1,047,808 |
| [nielsr/inkling-2-mini-url-agent-grpo-lora](https://huggingface.co/nielsr/inkling-2-mini-url-agent-grpo-lora/tree/a37ef199ad5fd504b62ffda29deac8dfafd1acbd) | 64 | 139,984,896 | 120 / 120 | 240 | 1,245,708,288 | 1,007,616 |
| [Episte/inkling2-mini-kernel-nullspace](https://huggingface.co/Episte/inkling2-mini-kernel-nullspace/tree/c88bcd84cf8c322eb48e4c0bc0952c8a8260ba07) | 16 | 30,867,456 | 120 / 120 | 240 | 948,436,992 | 749,568 |
| [cometadata/funding-extraction-inkling-2-mini-grpo-mixed-reward-multiformat-multilingual-peft](https://huggingface.co/cometadata/funding-extraction-inkling-2-mini-grpo-mixed-reward-multiformat-multilingual-peft/tree/8486f80809196b77b47c5f8461ab9c9f8814047f) | 64 | 6,550,092,288 | 145 / 193 | — | — | — |
| [nokeepai/Inkling-2-Mini-Prime-LoRA](https://huggingface.co/nokeepai/Inkling-2-Mini-Prime-LoRA/tree/1df2448526a5cd37a0eafbb36b29353059186ab2) | 32 | 1,458,438,144 | 0 / 216 | — | — | — |

The first nine contain only attention factors. The first covers the output projection on layers 4–23. Hermes and the three harness adapters also cover queries, keys and values. AntiLoop and URL add output gates. Blender also includes sink, relative bias and convolution projections. Kernel nullspace includes relative bias. Funding has an output head and packed expert factors. Prime has expert factors with a batch axis and a different attention naming scheme. We did not silently drop expert modules or guess aliases.

Matching requires a pair of two-dimensional factors of the declared rank, a resident BF16 matrix with those dimensions, and the exact name after standard wrapper removal. Mapped counts are structural. A loader, correct scaling, equivalent base weights, model-level scores, exact inverse and switching costs still require experiments. In particular Hermes names a 4-bit base, Blender names a local directory, and URL names a merged intermediate base.

Uses count the three passes through layers 6–17. Cost columns describe one dense 16-bit copy of the affected matrices and one float scale per output row. Omitted costs indicate incomplete mapping. These figures are neither measured memory overhead nor latency. They exclude unchanged tensors, factor storage, scratch and runtime. A single-site switch measurement cannot establish these whole-adapter times.

## Replay

Pass an empty metadata directory and the resident Inkling manifest to the following commands. The fetcher requests public JSON, eight length bytes and only the declared header range. It rejects a server returning the whole file. The Hub file SHA in pins.json is publisher metadata. Only configuration and header digests were computed locally.

```sh
python3 -B inspect_hub.py "$METADATA"
python3 -B compare.py "$METADATA" "$MANIFEST" | cmp - results.json
bash verify.sh
```
