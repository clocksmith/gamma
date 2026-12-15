# One resident model, three edited projections

The [protocol](PLAN.md) covers the same eight Hemlock development functions throughout. A pass requires termination, a valid parse and the right result on all 324 argument pairs. Converted gives credit after the existing output translation. Changed counts functions whose token sequence differs from the original run for that treatment.

| Arm | Pass /8 | Converted /8 | Changed /8 | Binary /16 | Lost | Full /16 | Lost |
|---|---:|---:|---:|---:|---:|---:|---:|
| base | 0 | 8 | 0 | 15 | 0 | 15 | 0 |
| library | 8 | 8 | 0 | 15 | 0 | 15 | 0 |
| fused | 8 | 8 | 0 | 15 | 0 | 15 | 0 |
| idle | 0 | 8 | 0 | 15 | 0 | 15 | 0 |
| sibling | 8 | 8 | 0 | 15 | 0 | 15 | 0 |
| cross | 8 | 8 | 1 | 15 | 0 | 15 | 0 |
| real | 8 | 8 | 0 | 15 | 0 | 15 | 0 |
| shift | 6 | 6 | 1 | 15 | 0 | 15 | 0 |
| no-spin | 7 | 7 | 0 | 15 | 0 | 15 | 0 |
| no-wave | 7 | 7 | 0 | 15 | 0 | 15 | 0 |
| side | 8 | 8 | 0 | 15 | 0 | 15 | 0 |
| shots | 8 | 8 | 0 | 15 | 0 | 15 | 0 |

Binary compares the two answers directly. Full permits any next token. Lost counts original successes lost, even if a different probe improved. The library and fused arms use the same two-bit LoRA. The no-spin and no-wave arms delete fitted terms. Only shift was refitted for translation alone.

## What survived the change

The sibling behavior check passed. The token identity check passed. The strict speed check passed. 100/100 verified calls finished in under 20 ms. Entry from BF16 and return to BF16 are separate.

| Operation | Count | Median ms | p99 ms | Maximum ms |
|---|---:|---:|---:|---:|
| All changes | 100 | 5.535 | 12.336 | 12.830 |
| ABC to BC | 10 | 8.261 | — | 12.830 |

Entry took 12.842 ms. The state after removing A matched direct BC on the registered hashes and factual logits. All three maps address one task. The last full checkpoint digest and base factual scores matched their initial values.

| Owner | One-time registration ms | Exit to BF16 ms |
|---|---:|---:|
| controls | 134.803 | 15.749 |
| embedded | 136.423 | 11.477 |
| side | 129.755 | 14.891 |

LoRA expansion took 0.526 ms and occupied 64,512 bytes. Each integer owner registered a three-packet menu. The side arm here uses the full integer grid. Its index is different from the smaller index in the [third-head experiment](../head_service/PLAN.md).

## One batch per method

The order is fixed. Select includes any transition from the previous state. Disconnect disables the reader and need not undo its weights. Generation includes prefill and decoding. The projection column counts a subset of generation time. These single observations cannot establish a speed advantage.

| Arm | Prompt tokens | Emitted | Cache bytes | Select ms | Generation s | Projections s | Disconnect ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| base | 568 | 272 | 565,446,096 | 0.002 | 43.336 | 0.268 | 0.024 |
| library | 568 | 281 | 565,446,096 | 0.020 | 43.086 | 0.274 | 0.013 |
| fused | 568 | 281 | 565,446,096 | 0.018 | 43.257 | 0.275 | 0.013 |
| idle | 568 | 272 | 565,446,096 | 0.024 | 48.392 | 0.258 | 0.018 |
| sibling | 568 | 281 | 565,446,096 | 5.077 | 43.451 | 0.265 | 0.015 |
| cross | 568 | 281 | 565,446,096 | 4.148 | 42.698 | 0.262 | 0.014 |
| real | 568 | 281 | 565,446,096 | 5.485 | 43.332 | 0.270 | 0.014 |
| shift | 568 | 289 | 565,446,096 | 16.021 | 45.162 | 0.272 | 0.017 |
| no-spin | 568 | 285 | 565,446,096 | 5.767 | 44.104 | 0.273 | 0.016 |
| no-wave | 568 | 285 | 565,446,096 | 5.746 | 43.819 | 0.261 | 0.019 |
| side | 568 | 281 | 565,446,096 | 12.626 | 42.741 | 0.268 | 0.016 |
| shots | 3648 | 281 | 1,776,554,456 | 0.002 | 65.251 | 0.376 | 0.012 |

Raw timing and preservation checks are in [the audit](audit.json). The [offline scorer](judge_phase.py) uses private token streams. The [independent verifier](audit_phase.py) checks the commitments, scores and timing from public records.
