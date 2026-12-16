# Selection and mixing inside the learned logit intervention

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| both | 11 | 11 | 15 | 0 | 4 | 14 |
| order | 0 | 4 | 15 | 0 | 15 | 16 |
| blend | 0 | 4 | 15 | 0 | 15 | 16 |
| byte | 11 | 11 | 15 | 0 | 4 | 14 |
| calibrated | 15 | 15 | 15 | 0 | 0 | 9 |

| Quantized order / weight gain | Validation hits | Loss |
|---|---:|---:|
| 1 / 1 | 156/163 | 0.19675 |
| 1 / 0 | 149/163 | 0.25256 |
| 0 / 1 | 148/163 | 0.27203 |
| 1 / 1.5 | 156/163 | 0.18474 |
| 1.5 / 1 | 155/163 | 0.18271 |
| 1.5 / 1.5 (selected) | 157/163 | 0.16955 |
| 1.5 / 0 | 154/163 | 0.20437 |
| 0 / 1.5 | 152/163 | 0.22269 |

| Arm | Order / weight gain | B | Changed sets | Local total variation | Parsed | Time s |
|---|---|---:|---:|---:|---:|---:|
| both | 1 / 1 | 12,328 | 91.58% | 0.0743 | 12 | 167.1 |
| order | 1 / 0 | 12,328 | 91.77% | 0.0000 | 0 | 157.7 |
| blend | 0 / 1 | 12,328 | 0.00% | 0.0768 | 0 | 160.6 |
| byte | 1 / 1 | 3,160 | 91.57% | 0.0743 | 12 | 158.1 |
| calibrated | 1.5 / 1.5 | 3,160 | 97.54% | 0.1072 | 16 | 149.2 |

Total 1008.3 s. Maximum process RSS 21,388,160 KiB.
