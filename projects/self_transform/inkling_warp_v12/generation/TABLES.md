# The eight new functions

Each request requires an entire function in the restricted Hemlock grammar, termination within 96 tokens and 324 correct values. A missing parse scores zero. Translation is a separate diagnostic on these same outputs. The 16 factual questions are reused development probes. The new losses column counts previously correct answers that changed to errors.

| Method | Terminated | Parsed | Correct | After translation | Facts /16 | New losses | Native misses |
|:--|--:|--:|--:|--:|--:|--:|:--|
| Base | 8 | 0 | 0 | 8 | 15 | 0 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| Syntax prompt | 8 | 1 | 1 | 1 | 15 | 0 | brook, chime, clockwise, feather, moss, paddle, pencil |
| Four examples | 8 | 8 | 8 | 8 | 15 | 0 | — |
| Full public LoRA | 8 | 8 | 8 | 8 | 15 | 0 | — |
| Rank four | 8 | 8 | 8 | 8 | 14 | 1 | — |
| Two-bit rank one | 8 | 8 | 8 | 8 | 15 | 0 | — |
| Seeded rank one | 8 | 0 | 0 | 5 | 15 | 0 | beacon, brook, chime, clockwise, feather, moss, paddle, pencil |
| Translation | 8 | 7 | 7 | 7 | 15 | 0 | clockwise |
| Three real shears | 8 | 8 | 8 | 8 | 15 | 0 | — |
| Sibling turn and waves | 8 | 8 | 8 | 8 | 15 | 0 | — |
| Cross-group turn and waves | 8 | 7 | 7 | 7 | 15 | 0 | paddle |
| Sibling without turn | 8 | 7 | 7 | 7 | 15 | 0 | paddle |
| Sibling without waves | 8 | 7 | 7 | 7 | 15 | 0 | paddle |
| Sibling without either | 8 | 4 | 4 | 4 | 15 | 0 | brook, clockwise, moss, paddle |

## Fitting and serving

Times are seconds for one development batch of eight requests, in fixed order. The input columns show original prompt length summed across lanes and the number of distinct prefix nodes computed. Cache is allocated model history in bytes. The arm total includes setup, replay checks and teardown. The three prompt arms reuse the original factual checks. Shared gradient preparation is charged to each fit. In the training columns every token saw its correct predecessors.

| Arm | Fit hits /280 | Fit NLL | Fit s | Input tokens | Nodes | Prefill s | Output tokens | Decode s | Cache B | Arm s |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Base | — | — | — | 568 | 437 | 19.01 | 272 | 23.19 | 565446096 | 42.32 |
| Syntax prompt | — | — | — | 880 | 476 | 20.30 | 238 | 21.40 | 688129800 | 41.83 |
| Four examples | — | — | — | 3648 | 822 | 36.63 | 281 | 25.26 | 1776554456 | 62.00 |
| Full public LoRA | — | — | — | 568 | 437 | 19.70 | 281 | 25.11 | 565446096 | 84.14 |
| Rank four | 280 | 0.0000164 | 317.84 | 568 | 437 | 18.49 | 281 | 22.73 | 565446096 | 75.29 |
| Two-bit rank one | 280 | 0.0004357 | 318.26 | 568 | 437 | 18.81 | 281 | 23.33 | 565446096 | 76.21 |
| Seeded rank one | 261 | 0.1573618 | 318.40 | 568 | 437 | 18.85 | 271 | 24.29 | 565446096 | 76.93 |
| Translation | 280 | 0.0776361 | 326.82 | 568 | 437 | 18.70 | 285 | 23.96 | 565446096 | 76.79 |
| Three real shears | 280 | 0.0747744 | 325.99 | 568 | 437 | 18.58 | 281 | 22.55 | 565446096 | 75.70 |
| Sibling turn and waves | 280 | 0.0732420 | 330.10 | 568 | 437 | 18.63 | 281 | 22.93 | 565446096 | 75.32 |
| Cross-group turn and waves | 280 | 0.0727326 | 330.20 | 568 | 437 | 18.73 | 285 | 24.26 | 565446096 | 77.12 |
| Sibling without turn | — | — | — | 568 | 437 | 18.66 | 285 | 24.24 | 565446096 | 76.46 |
| Sibling without waves | — | — | — | 568 | 437 | 18.59 | 285 | 24.10 | 565446096 | 76.64 |
| Sibling without either | — | — | — | 568 | 437 | 18.64 | 297 | 24.49 | 565446096 | 77.03 |

## Placement and removal

Serving only. Wall times include the two flat hashes for each in-place change. Unmerged LoRAs are decoded into FP32. Releasing the hook list is different work from undoing a weight program. The columns for row and pair data exclude the shared sine table, instructions, Python and runtime allocations. See also the [optimized CPU path](../gqa_cpu/PLAN.md).

| Method | File B | Active factor B | Expanded instruction B | Attach or apply ms | Remove ms | Changed words | Parity ranks 11 / 17 / 23 |
|:--|--:|--:|--:|--:|--:|--:|:--|
| Rank four | 258096 | 258048 | 0 | 0.605 | 0.003 | 0 | — |
| Two-bit rank one | 4092 | 64512 | 0 | 0.636 | 0.003 | 0 | — |
| Seeded rank one | 4092 | 64512 | 0 | 1.169 | 0.003 | 0 | — |
| Translation | 4092 | 0 | 22344 | 83.823 | 97.085 | 14056761 | 0 / 0 / 0 |
| Three real shears | 4092 | 0 | 22344 | 114.034 | 115.121 | 14140552 | 1971 / 2016 / 1977 |
| Sibling turn and waves | 4092 | 0 | 22344 | 117.510 | 142.508 | 14140959 | 2048 / 2048 / 2048 |
| Cross-group turn and waves | 4092 | 0 | 22344 | 122.817 | 116.460 | 14140806 | 2048 / 2048 / 2048 |
| Sibling without turn | 4092 | 0 | 22344 | 115.197 | 123.869 | 14140108 | 2033 / 2038 / 2027 |
| Sibling without waves | 4092 | 0 | 22344 | 113.398 | 119.661 | 14140659 | 2028 / 2004 / 2004 |
| Sibling without either | 4092 | 0 | 22344 | 90.617 | 95.423 | 14091294 | 0 / 0 / 0 |

The full adapter occupied 4,184,028,680 bytes on disk and 4,181,139,456 active factor bytes. It loaded in 3.45 s. The entire session lasted 2897.78 s, including a 7.28 s checkpoint load. Peak process RSS was 29.940 GiB. The CPU model had six threads.

Parity rank is a lower bound on ordinary rank. An even displacement can have parity rank zero with substantial movement. The upper bound is 2,048 touched columns, so equality certifies the rank for the two combined programs. The methods have different realized distances. Exact causal attribution of a nonlinear advantage would also need a movement-matched comparison.

The development advantage criterion failed. All tests are in [audit.json](audit.json).
