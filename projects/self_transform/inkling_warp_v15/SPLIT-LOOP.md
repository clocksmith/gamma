# One split fit of the expert-score edit: the rule, fixed before the run

Written on 2026-12-30 at 02:15Z from the reviewer's design, before the runner existed. The run started at 02:17:59Z. This file was first published together with the [result](SPLIT-LOOP-RESULT.md), so the order rests on our own record.

## Fit
- Train only these twelve rows from zero: slots 18, 20, 22, 24, 26, 28 (loop 2, layers 6, 8, 10, 12, 14, 16) and slots 31, 33, 35, 37, 39, 41 (loop 3, layers 7, 9, 11, 13, 15, 17).
- That is 1,536 trainable offsets and twelve active calls, as in each single-loop fit. Each layer from 6 to 17 is edited exactly once.
- Everything else as in the single-loop run ([its rule](ONE-LOOP.md)): order 151901 only, 16 updates, the lower validation loss at update 8 or 16, the same masking, quantizing and checks.
- Two versions of the one fit: the eight gains by validation loss, and the equal-norm control against the joint edit of the same order (28.29611).
- No longer training, no second assignment of layers, no tied version. One fit.

## Reading
- At least 12 of 16 native in either version: 1,536 offsets can suffice under one assignment of layers to loops. Parameter count alone isn't a ceiling here.
- Fewer than 12 in both: open. A miss cannot distinguish a poor assignment from insufficient capacity.
- Neither outcome proves that one loop passes something to the other.
- Report lost facts separately. They don't change the reading above, but a clean result needs all 15.
- A digest or undo failure voids the run. Incomplete means untested.
- Report both versions whichever way they go. One training order, sixteen much-used functions, and four examples in the prompt solve all of them.
