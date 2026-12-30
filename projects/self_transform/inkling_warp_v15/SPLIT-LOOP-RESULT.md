# A half-size edit split over both loops solved 2 or 3 of 16 functions

**Open: this miss cannot distinguish a poor assignment of layers from insufficient capacity.** All three edits trained with 1,536 offsets missed: loop 2 alone, loop 3 alone, and this split. An [earlier compressed edit](BITS-RESULT.md) with only 720 nonzero offsets solved 12, 14 and 15. So a small final edit can work. That one was cut down from a fit with 3,072 trainable offsets, and it acts on every one of the twelve layers in both loops.

[Rule, fixed before the run](SPLIT-LOOP.md) · [Run log](receipts/split01.jsonl) · [Runner](offset_split.py) · [Single-loop result](ONE-LOOP-RESULT.md) · [Joint result](BLEND-RESULT.md)

## Why this was run

[The single-loop fits](ONE-LOOP-RESULT.md) changed two things at once: where the edit acts, and how many offsets it has. This fit keeps the smaller size and acts on both loops, with even layers 6 to 16 on loop 2 and odd layers 7 to 17 on loop 3. Each layer is edited once, as in the single-loop fits.

## Result, first training order only

| Edit | Offsets | Strength | Functions solved | Solved after translation | Facts kept | Validation loss |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Split over loops 2 and 3 | 1,536 | chosen on validation, 1.5 | 2/16 | 2/16 | 15/15 | 0.254 |
| Split over loops 2 and 3 | 1,536 | matched to the joint edit, 1.913 | 3/16 | 3/16 | 15/15 | not measured |
| Loop 2 alone, [earlier](ONE-LOOP-RESULT.md) | 1,536 | chosen, then matched | 2/16, 1/16 | 9/16, 9/16 | 15/15 | 0.266 |
| Loop 3 alone, [earlier](ONE-LOOP-RESULT.md) | 1,536 | chosen, then matched | 1/16, 1/16 | 1/16, 1/16 | 14/15 | 0.256 |
| Loops 2 and 3, [earlier](BLEND-RESULT.md) | 3,072 | chosen on validation, 1.5 | 15/16 | 15/16 | 15/15 | 0.170 |
| The same fit, [compressed](BITS-RESULT.md) | 720 nonzero | matched per row to its source | 12/16 | 14/16 | 15/15 | 0.185 |

The pass mark was 12 in either version. "Matched" means the same total offset size as the joint edit, not the same effect on the model. Validation loss is for the chosen strength.

## What separates the hits from the misses

In this table every version reaching 12 acted on 24 calls: each of the twelve layers, in both loops. All six versions acting on 12 calls missed. Acting on 24 calls alone was insufficient. At unit gains the joint fit [solved 11/16](BLEND-RESULT.md). The number of offsets in the final edit doesn't sort them, because 720 were enough and 1,536 weren't. This comparison was made after the results were known, across edits that were fitted differently, so it's a lead and not a finding.

## What it doesn't show

- **Why the split missed.** One assignment of layers to loops was tried. Another could do better. Having fewer offsets to train could also matter, even if fewer are enough in the end.
- **That both loops are needed, or aren't.** This kind of edit can only act on 12 calls in one loop, so one loop alone can't be compared with 24 calls.
- **Anything beyond this screen.** It's one training order with 16 updates, on 16 functions that have been used many times. Four examples in the prompt solve all 16.

We stop this line of tests here. No other assignment, longer training or second order is planned.

## Run and checks

One Jupiter processor job with six threads took 991 seconds and peaked at 29,356,992 KiB. The first training step gave exactly the joint fit's loss. The unused rows stayed exactly zero. The whole model matched its original digest after the fit and after each version. Answers were graded on Mars with the scorer used for the single-loop fits.

Check SPLIT-LOOP-RESULT.sha256. Run `python3 -B test_offset_split.py` for the tests without the model.
