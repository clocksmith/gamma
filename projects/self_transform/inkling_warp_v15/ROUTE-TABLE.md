# Selection under exact protected-route constraints

The 15,216 protected positions produced 1,365 unique conflicts. The cut kept 2,167 of 3,051 individually safe moves.

| Feasible method | Total priority | Layers matching optimum |
|---|---:|---:|
| side | 26,103,505 | 0/24 |
| greedy | 41,221,663 | 2/24 |
| degree | 42,368,116 | 9/24 |
| chosen | 42,459,903 | 24/24 |

Total priority before compatibility checks was 51,752,707. The graph and certificate file occupies 90,878 bytes.

| Protected replay | Order changes | Set changes | Logits identical | Install ms | Undo ms |
|---|---:|---:|---|---:|---:|
| chosen | 0 | 0 | True | 9.576 | 0.281 |
| all | 8,265 | 3,264 | False | 0.582 | 0.131 |

On 50,304 other positions, 36,561 ordered lists and 18,444 sets changed. First choices changed on 4 of 16 prompts. Mean per-layer peak to average traffic changed from 10.5125 to 10.5127.
