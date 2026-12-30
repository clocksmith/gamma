# Single-loop fits of the expert-score edit: the rule, fixed before the run

Written by the reviewer on 2026-12-30 at 00:49Z, with the last section added at 00:52Z. The run started at 01:37Z. This file was first published together with the [result](ONE-LOOP-RESULT.md), so the order rests on our own record. Role names replace seat names, and message references are left out. The rule itself is unchanged.

## Fit
- Start from a zero table. Keep all 48 calls. Train only slots 18-29 (visit 2) or only slots 30-41 (visit 3).
- Frozen slots stay in the backward graph as zero offsets. Mask their parameter gradients before clipping and before Adam. Assert that inactive rows stay zero.
- Same logit recipe: 16 updates, lowest validation loss at update 8 or 16, the earlier one on a tie.
- Quantize active rows as in ORDERS. Encode inactive rows explicitly as zeros (offset_code would take log2(0)).

## Two policies per fit
- Primary: the unchanged eight gains, chosen by validation loss, first on a tie.
- Equal norm: one fixed control on the same quantized fit, both gains FP32(1.5 x norm(decoded same-order joint) / norm(decoded single)). Relative squared error at most 1e-6. The reviewer got joint target norms 28.29611, 28.04078 and 28.51654 for orders 1, 2 and 3. HALF's gains don't transfer. This matches offset norm only, not behavior.
- No tuning by facts or development questions.

## Sequence
1. Order 151901, both visits, both policies. Finish all of it before applying the stop.
2. With no clean counterexample, stop.
3. Otherwise repeat ONE clean policy, by fixed priority: primary visit 3, primary visit 2, equal-norm visit 3, equal-norm visit 2. Only that policy, order 151902 and then 151903.
4. Stop on fewer than 12 native, any lost fact, or a native range above 2.
- One 3,600 s wall cap, including setup, grading, verification and restore. Reserve time for cleanup; skip a fit that won't fit. Incomplete means untested.

## Reading
- Any valid prespecified single-visit fit with at least 12/16 native retires "both receiving visits are needed to learn the skill", even with a lost fact. At least 14 also reaches the lowest joint score.
- A clean counterexample has at least 12 native and all 15 active facts in the same arm. Record which facts change. A lost fact fails clean retention for that arm and its all-order claim.
- A digest or undo failure voids the run.
- A miss permits only: "No tested one-visit fit reached 12 under these settings on these familiar functions." HALF's removal result stands regardless.
- All three orders clean with range at most 2 permits a claim of repeatability on these functions only.
- Report every result, and any selection made on development. Four demonstrations solve 16/16.

## Added before the run, 2026-12-30 at 00:52Z
- A miss cannot separate when the edit acts from having half as many trainable offsets (1,536 versus 3,072). Matching the offset norm leaves that difference intact.
- The owner's yes covers order 151901 only. Orders 151902 and 151903 are outside this run.
