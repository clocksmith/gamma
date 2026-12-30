# Trained on one loop alone, the expert-score edit solved 1 or 2 of 16 functions

**No tested one-visit fit reached 12 under these settings on these familiar functions.** The same recipe trained on loops 2 and 3 together solved 15, 15 and 14 in three training orders. These fits changed both the timing and the number of trainable offsets.

[Rule, fixed before the run](ONE-LOOP.md) · [Run log](receipts/loop01.jsonl) · [Runner](offset_loop.py) · [Joint result](BLEND-RESULT.md) · [Other joint orders](ORDERS-RESULT.md) · [Earlier half-removal test](HALF-RESULT.md)

## Why this was needed

[An earlier test](HALF-RESULT.md) switched off half of an edit that had been trained on both loops, and got 0 of 16. That shows the two trained halves depend on each other. It doesn't show that one loop couldn't have learned the task by itself. Here each loop got its own training from zero.

## Result, first training order only

| Edit | Strength | Functions solved | Solved after translation | Facts kept | Validation loss |
| --- | --- | ---: | ---: | ---: | ---: |
| Loop 2 alone | chosen on validation, 1.5 | 2/16 | 9/16 | 15/15 | 0.266 |
| Loop 2 alone | matched to the joint edit, 2.166 | 1/16 | 9/16 | 15/15 | not measured |
| Loop 3 alone | chosen on validation, 1.5 | 1/16 | 1/16 | 14/15 | 0.256 |
| Loop 3 alone | matched to the joint edit, 1.815 | 1/16 | 1/16 | 14/15 | not measured |
| Loops 2 and 3, [earlier run](BLEND-RESULT.md) | chosen on validation, 1.5 | 15/16 | 15/16 | 15/15 | 0.170 |

"Matched" means that the total size of the offsets equals the joint edit's. It doesn't mean that the effect on the model is equal. Loop 3 alone lost the fact keep-11 at both strengths.

Translation rescued 7 and 8 native misses for loop 2 at the two strengths, and none for loop 3. This is an observation from one training order, not something we set out to test.

## What it doesn't show

- **Timing or size.** A miss cannot separate when the edit acts from having half as many trainable offsets (1,536 versus 3,072). Matching the offset norm leaves that difference intact.
- **More training.** Validation loss was lower at update 16 than at update 8 for both loops (0.343 to 0.288, and 0.335 to 0.272). The joint fit had the same 16 updates and reached 0.198. Longer single-loop training wasn't tried.
- **Other orders, tasks or models.** This is one training order on 16 functions that have been used many times. Four examples in the prompt solve all 16.
- **Loop 1.** Neither this edit nor the joint one touches it.
- **A contrast with attention.** [An attention edit](VISITS-RESULT.md) used on one late loop at matched strength solved 15 of 16, but kept 14 of 15 facts. That edit was trained on all loops and also corrects the outer layers, so the two tests aren't the same.

## Run and checks

One Jupiter processor job with six threads took 1,787 seconds and peaked at 29,404,696 KiB. The first training step gave exactly the joint fit's loss. The frozen half stayed exactly zero in every update and every stored file. The whole model matched its original digest after each fit and each version. Answers were graded on Mars, where the same grader first reproduced three published score files byte for byte.

Check ONE-LOOP-RESULT.sha256. Run `python3 -B test_offset_loop.py` for the tests without the model.
