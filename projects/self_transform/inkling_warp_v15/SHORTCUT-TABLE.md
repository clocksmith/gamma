# Shorter schedules on Hemlock development

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| once | 0 | 1 | 8 | 0 | 15 | 16 |
| twice | 2 | 2 | 8 | 0 | 13 | 16 |
| scalar | 4 | 5 | 8 | 0 | 11 | 16 |
| linear | 0 | 0 | 11 | 0 | 15 | 16 |
| groups | 0 | 0 | 7 | 0 | 15 | 16 |
| angle | 0 | 0 | 14 | 0 | 15 | 16 |

| Arm | Visits | Combined bytes | Emitted | Cache bytes | Prefill s | Decode s |
|---|---:|---:|---:|---:|---:|---:|
| once | 24 | 15,984 | 989 | 307,889,744 | 29.30 | 82.28 |
| twice | 36 | 15,984 | 864 | 461,833,808 | 38.43 | 100.67 |
| scalar | 36 | 15,992 | 767 | 461,833,808 | 37.32 | 80.77 |
| linear | 36 | 16,016 | 1390 | 461,833,808 | 38.24 | 115.58 |
| groups | 36 | 16,368 | 904 | 461,833,808 | 37.57 | 89.87 |
| angle | 36 | 16,208 | 1536 | 461,833,808 | 37.56 | 105.79 |

A plain exit preserves all the original successes and factual controls — no.

Two more native successes than each control while preserving all required behavior — no.
