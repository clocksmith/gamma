# Predicted order before any new mask grades

Predicted decrease in mean training token loss using the negative derivative along the saved correction at zero strength.

| Rank | Mask | Predicted decrease |
|---:|---|---:|
| 1 | core | 0.7974227 |
| 2 | vonly | 0.6712694 |
| 3 | middlekv | 0.4964024 |
| 4 | qonly | 0.3975696 |
| 5 | outer | 0.3367817 |
| 6 | konly | 0.0653654 |

Commitment `6f6f6673871613962f6e5490ca137ac6f1eeb135f0e83ee771f0413467b2c505`.

# Family masks after prediction

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| v111 | 15 | 15 | 15 | 0 | 0 | 0 |
| qonly | 0 | 5 | 15 | 0 | 15 | 16 |
| konly | 0 | 9 | 15 | 0 | 15 | 16 |
| vonly | 15 | 15 | 15 | 1 | 1 | 3 |
| core | 12 | 12 | 15 | 0 | 3 | 6 |
| middlekv | 8 | 8 | 15 | 1 | 8 | 9 |
| v000 | 0 | 0 | 15 | 0 | 15 | 16 |

Outer is v000. Memory counts the BF16 words touched if installed. Each arm actually ran as a sidecar.

| Mask | Attention BF16 bytes | Forward corrections per token | Native | Facts |
|---|---:|---:|---:|---:|
| qonly | 339,738,624 | 48 | 0 | 15 |
| konly | 113,246,208 | 48 | 0 | 15 |
| vonly | 113,246,208 | 48 | 15 | 15 |
| core | 283,115,520 | 108 | 12 | 15 |
| outer | 283,115,520 | 36 | 0 | 15 |
| middlekv | 113,246,208 | 72 | 8 | 15 |

Spearman rank correlation 0.8804062740424285. At most half of installed words, 14 or more native and all facts True.
