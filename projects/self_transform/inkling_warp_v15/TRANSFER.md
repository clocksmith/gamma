# Does a fixed expert set depend on which program produced it?

**Could ordinary prompting or an unadapted calibration use the same storage saving?** A program-specific expert set is useful only if a generic set fails on the same workload, or if adapting it makes some other important cost measurably lower. Test the four-example rival before writing a physical implementation.

## Inputs and controls

This is a follow-up on the open [fixed allocation panel](RESIDENT.md). At design time both uniform and visits had already passed for generation following the full prompt. Use the original selection rule over the entire panel, whole before tail, then uniform, visits, energy and cover. Do not replace the winner on a transfer miss. If nothing passed at 16 functions and 15 facts, stop.

Take the selected set from that experiment (fresh) and repeat its construction with all attention corrections disabled (base). Both calibrations process the same 16 fitting pairs once through four trees. The counts include prompt and output positions. Keep the same byte cost, ordering, graph, expert widths, selection bias and phase. Do not use the development requests to change the set.

Run each set under the following three conditions. Reuse the original selected observation for fresh under its own set.

| Program | Input | Bytes including mask |
|---|---|---:|
| fresh | First independent attention fit | 12,784 |
| timed | Scheduled e101 correction | 16,368 |
| shots | Ordinary model with four training examples | 424 plus context |

These sizes count the portable program with implicit phase from this fixed model variant. Charge bindings, mask expansion, the shared interpreter, prompt and retained state separately. The examples still cost tokens. Use the ordinary factual prompts for shots, without code examples.

## Decision

Require 15/15 retained answers before generation, then 16/16 native to advance that configuration. For tail require identical full prompt fact vectors and identical first code logits to each corresponding full execution. Verify the complete model digest and probe logits after each arm. Count changed texts relative to each full method. An ineligible run has no measured generation score.

* A passing base-calibrated arm prevents a necessity claim about program-specific calibration for that arm.
* A passing prompted arm makes this a candidate for **ordinary inference** and a required rival. In particular, when one set supports all three, use that shared set for the next comparison, preferring base on a tie. Opposite outcomes on a pair of known cases would need new tasks and separate calibration for each contender before suggesting a specialization advantage.
* No inference about fresh quality, GPU cost, arbitrary cache reuse or rung promotion follows. The phase and profile were selected on the same development set.

## Reproduction

Use TRANSFER.sha256 and the pinned [CPU worker](SMALLFIT.md). From this directory get the phase, method and digest with `python3 -B -c 'import transfer_report as r; print(*r.pick())'` on Mars. Transfer only the selected .bin, code and worker dependencies. On Jupiter run python3 -Bu transfer_bank.py NEW_DIRECTORY PHASE METHOD DIGEST with one model, six threads, under 52 GiB RSS, 40 minutes and 4 MiB new scratch. Grade completed functions on Mars with the same open grader. Recount using python3 -B transfer_report.py transfer01. No new evaluation keys, novel inputs or sealed data.
