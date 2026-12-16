# Selection and logit tables

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| bias1 | 0 | 5 | 15 | 0 | 15 | 16 |
| intbias1 | 0 | 5 | 15 | 0 | 15 | 16 |
| repeat1 | 0 | 5 | 15 | 0 | 15 | 16 |
| bias2 | 0 | 6 | 15 | 0 | 15 | 16 |
| intbias2 | 0 | 5 | 15 | 0 | 15 | 16 |
| bias3 | 0 | 6 | 15 | 0 | 15 | 16 |
| intbias3 | 0 | 6 | 15 | 0 | 15 | 16 |
| logit1 | 11 | 11 | 15 | 0 | 4 | 14 |

| Arm | Packet B | FP32 data B | Best step | Validation loss | Decode incl. prefill s | Peak cache B |
|---|---:|---:|---:|---:|---:|---:|
| bias1 | 12,328 | 12,288 | 16 | 0.28726 | 112.86 | 615,777,872 |
| intbias1 | 3,160 | 12,288 | – | – | 113.12 | 615,777,872 |
| repeat1 | 12,328 | 12,288 | – | – | 113.45 | 615,777,872 |
| bias2 | 12,328 | 12,288 | 16 | 0.28857 | 113.28 | 615,777,872 |
| intbias2 | 3,160 | 12,288 | – | – | 113.77 | 615,777,872 |
| bias3 | 12,328 | 12,288 | 16 | 0.29741 | 114.72 | 615,777,872 |
| intbias3 | 3,160 | 12,288 | – | – | 114.62 | 615,777,872 |
| logit1 | 12,328 | 12,288 | 16 | 0.19760 | 120.35 | 615,777,872 |

Selection-only FP32 range 0 to 0 of 16. Quality screen failed. Repeat matched tokens, factual logits and all recorded ordered top-eight selections.

Wall 2737.91 s. Peak RSS 29,571,712 KiB. Single engineering clocks include routing measurements on expert arms. No timing qualification follows from these values.
