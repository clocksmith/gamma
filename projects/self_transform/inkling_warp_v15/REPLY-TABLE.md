# Add an outgoing edit to an ordinary declaration

Wins and losses are relative to the corresponding ordinary start, before any formatting repair.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| smallheader | 15 | 15 | 15 | 1 | 0 | 13 |
| fullheader | 16 | 16 | 15 | 2 | 0 | 14 |
| fullfn | 1 | 1 | 15 | 1 | 0 | 14 |
| smallfn | 0 | 0 | 15 | 0 | 0 | 9 |

| Arm | Supplied tokens | Later inputs | Batched corrections | Incremental s |
|---|---:|---:|---:|---:|
| smallheader | 133 | 721 | 5376 | 69.55 |
| fullheader | 133 | 700 | 11556 | 66.85 |
| fullfn | 16 | 789 | 13500 | 77.81 |
| smallfn | 16 | 798 | 6480 | 82.18 |

All prompt states and first logits matched the unmodified run. CPU wall 661.8 s.
