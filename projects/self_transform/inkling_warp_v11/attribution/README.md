# A common cutoff explains most of the early fall in fitting loss

After three updates on the original public decision tables, average fitting loss fell from 1.69404 to 0.95786. A decrease of 0.60892 out of 0.73618 (82.71%) was in the part of loss that one offset per table could remove. In fact adding just that offset to each **starting** set of scores gave a lower average fitting loss, 0.92268. It would leave every pair in its original order.

After 25 ordinary updates the loss reached 0.53577 and the fraction fell to 66.41%. Within-pair separation also improved. Its contribution to loss fell from 0.89162 to 0.52728. A cutoff cannot produce that reduction. The three tables contain only 24 fitting cases and are directly executable as code.

[Question fixed during the run](PLAN.doc.jsonl) · [All conditions](TABLES.doc.jsonl) · [Source fits and margins](../revisit/) · [Independent calculation](independent.py)

## What the statistic means

For an opposite-label pair with positive-case score p and negative-case score n, the best private offset is −(p+n)/2. It centers those two scores on zero. The resulting loss depends just on the gap p−n. Subtract the mean of these private minima from the best loss attainable with one offset per task to get the remaining cost of incompatible pair centers. The final component is the gap between the observed loss and that common optimum. In an equally balanced task, the common optimum requires only unlabeled scores and knowledge of the class counts. Private offsets use the labels and pairings.

The split is exact on the recorded scores. It does not identify which gradients caused the shared change. The numbers describe fitting and do not estimate performance on new tasks. A calibration that achieves a given loss need not give the same decisions or margins as the adapter.

## Verify

Run `bash verify.sh` here. [split.py](split.py) replays the [288 fitting margins](../revisit/fits.jsonl) and checks validation against the independent decision scorer. [independent.py](independent.py) recomputes every fitting component using its own parser, bisection of a sum of hyperbolic tangents, and direct recentering. [values.json](values.json) records the three components, per-setting changes, and the effect on known validation cases of carrying over a cutoff chosen on the eight fitting outputs for that task. No classifier is trained or selected with these results.
