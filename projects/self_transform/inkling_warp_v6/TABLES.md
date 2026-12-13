## Decisions

All eight arms use the same 48 held-out messages. A pair counts only
when both messages are correct. The final 40 follow two common blocks.
Gains and losses are relative to the zero-shot instruction.

| Method | Refund /24 | Delivery /24 | Total /48 | Pairs /24 | Last 40 | Fixed | Lost | FP | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Instruction | 24 | 23 | 47 | 23 | 40 | 0 | 0 | 1 | 0 |
| Four examples | 14 | 17 | 31 | 7 | 27 | 0 | 16 | 17 | 0 |
| Reset readout adapter | 24 | 23 | 47 | 23 | 40 | 0 | 0 | 1 | 0 |
| Cumulative readout adapter | 24 | 23 | 47 | 23 | 40 | 0 | 0 | 1 | 0 |
| Offset, frozen | 24 | 23 | 47 | 23 | 40 | 0 | 0 | 1 | 0 |
| Offset, evolving | 24 | 23 | 47 | 23 | 40 | 0 | 0 | 1 | 0 |
| Swaps, frozen | 24 | 23 | 47 | 23 | 40 | 0 | 0 | 1 | 0 |
| Swaps, evolving | 24 | 22 | 46 | 22 | 39 | 0 | 1 | 2 | 0 |

## Recorded costs

GPU timings cover scoring the 48 requests with a single target position
and include hidden-state readback. Four-shot does a fresh prefill. Device
loading, smoke checks, fitting and swaps are separate.

| Method | Input tokens | Total seconds | Median ms | Maximum ms |
| --- | ---: | ---: | ---: | ---: |
| Instruction | 2801 | 66.29 | 1376.7 | 1657.8 |
| Four examples | 6405 | 149.36 | 3109.6 | 3543.9 |
| Swaps, frozen | 2801 | 66.87 | 1383.9 | 1673.6 |
| Swaps, evolving | 2801 | 66.43 | 1374.4 | 1673.0 |

Obtaining the 48 support vectors took 67.29 s once. Fitting on CPU then took the following times. Both swap arms also ran the scalar comparison.

| Method | Total fit ms | Median per block ms |
| --- | ---: | ---: |
| Swaps, frozen | 71.94 | 6.12 |
| Swaps, evolving | 70.27 | 6.00 |
| Reset readout adapter | 25.01 | 1.95 |
| Cumulative readout adapter | 32.47 | 2.69 |

These controls share a base feature capture. Adapters were evaluated on
the host. Their times exclude any GPU installation. Scores are forced
binary choices, so none of the times estimate open generation speed.

| Action | Count | Median dispatch ms | Median with verification ms | Max verified ms |
| --- | ---: | ---: | ---: | ---: |
| exchange install | 14 | 0.353 | 0.742 | 2.028 |
| exchange revert | 14 | 0.565 | 1.181 | 3.024 |
| identity install | 10 | 0.261 | 0.480 | 1.069 |
| identity revert | 10 | 0.491 | 1.042 | 2.939 |
