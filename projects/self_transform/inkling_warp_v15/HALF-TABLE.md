# Training order and depth on the same experts

| Orders | Second visit | Third visit | Difference |
|---|---:|---:|---:|
| 1, 2 | 0.678944 | 0.805620 | 0.126676 |
| 1, 3 | 0.697237 | 0.830132 | 0.132896 |
| 2, 3 | 0.712629 | 0.869034 | 0.156405 |

Third-order prediction met.

# Native results

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| early1 | 0 | 6 | 15 | 0 | 15 | 16 |
| late1 | 0 | 0 | 15 | 0 | 15 | 16 |
| earlyEqual1 | 0 | 9 | 15 | 0 | 15 | 16 |
| lateEqual1 | 0 | 0 | 15 | 0 | 15 | 16 |

First-order stop. No claim about later orders.
