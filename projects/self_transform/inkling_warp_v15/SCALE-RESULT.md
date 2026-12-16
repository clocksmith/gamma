# Packing removed most of the visible cost at 16 corrections

**The 12 quiet packed comparisons cost 3.21% to 3.76% extra GPU block time. Only five of six required controls were quiet, so the predeclared 5% decision remains unresolved.** There is no reason here to build a GPU installer for Reploid. Its [pinned provider](CONTEXT.md) admits one adapter at a time. A collection of 16 available skills need not execute all 16 on every token.

| Simultaneous corrections | Individual dispatches | Packed dispatch | Ideal packed saving if every correction became free |
|---:|---:|---:|---:|
| 2 | +1.404% | +0.956% | 0.947% |
| 4 | +2.602% | +1.621% | 1.595% |
| 8 | +5.169% | +2.479% | 2.419% |
| 16 | +10.315% | +3.379% | 3.269% |

The middle columns are medians of paired extra time relative to unmodified blocks. The right column uses the slower version as denominator. All are descriptive. The frozen [analysis](SCALE-TABLE.md) includes every quiet contrast, recording time, prefill and decode. The largest remaining unchanged-versus-unchanged contrast was 0.3848%. One cannot replace the missing control by borrowing that number from another run.

## What the device actually did

The physical RDNA 3 WebGPU replay on Jupiter finished all three stages, 6, 36 and 6 block visits, in about 44 minutes including setup and [scheduled pauses](WINDOW.md). Each stage had eight verification rows and 204 measurements. All 636 rows matched their required continuation and logit digests. Two of 612 measured rows overlapped public GPU work, both in the middle stage. One was serial 16, pair 5, order 0. The other was control 3, order 0. The whole affected reciprocal unit was excluded in each case. Both provider processes were still present and the service reported ready after the run. Both GPU leases were released.

[Arithmetic checks](SCALE-CHECK.txt) used nonzero and zero gains on the correction path. Timings used neutral gains supplied at runtime, with changing factor buffers and identical token histories. This keeps trajectory effects out of the cost comparison. The factors are rotations of one vector bank. There are no sixteen trained skills in this timing. The 32-token replay is staged, excludes the output head from block timestamps and never measured a live chat request.

A subsequent [sensitivity calculation](CEILING-TABLE.md) asks how much budget remains for installing and removing the program. With 16 packed corrections and exactly these block clocks, even a free switch falls short of a 5% saving by a median 38.91 ms per trace. This addresses the recorded device clocks only. Host recording, cancellations, context reuse and real generation length can change whole-request economics. The separate [single-correction result](TWIN-RESULT.md) remains unchanged.

## Recount

Follow [SCALE](SCALE.md) with the [validated shader](SCALE-CHECK.md), [windowed harness](WINDOW.md) and [preflight](SCALE-CHECK.txt). Verify SCALE-RESULT.sha256. Run `python3 -B gpu/scale_report.py receipts/scale01` and `python3 -B gpu/ceiling.py receipts/scale01`. The [raw stage records](receipts/scale01) retain excluded rows.
