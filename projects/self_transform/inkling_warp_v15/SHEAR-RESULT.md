# Recombining existing vocabulary rows improved 14 paths and only one over a simple rule

**The 15,161-byte correction got 30 of 64 validation paths. A 3,737-byte table of offsets got 29.** The [frozen test](SHEAR.md) required 40 before generating on the 128 open requests, and a lead of five over every alternative to support the vocabulary choice. Neither threshold was reached. Stop this correction.

[Scores and pairs](SHEAR-TABLE.md) · [Worker record](receipts/shear01.jsonl) · [Hashes](SHEAR-RESULT.sha256)

## Why the controls matter

With the correct previous tokens supplied, the uncorrected catalog selected the right token at every required decision for 16 requests. Using other vocabulary rows to adjust the scores of competing names and separators corrected 15 of the misses and lost one success. But applying the same approach to permuted coordinates got 29. Reading unrelated rows got 28. A fixed offset table, using just the grammar stage plus the supplied domain or the already emitted action, got 29 and the lowest mean loss. The vocabulary program solved three that table missed and lost two. The table still uses the original model scores on every decision.

The current-state part of the vocabulary correction had numerical rank 63. The alternative without an initial-state reading had rank 64 and got 29. Even a control with zero current-state correction achieved that count. These comparisons offer little support for higher rank as the explanation for the original improvement.

## What was checked

All 82 batches of frozen features and targets matched. Each method had four regularization choices. Selection used the lowest validation loss of the serialized program. This exposes the same data used for the path counts. Restating the correction as a product of output rows agreed to maximum absolute error 0.0000229 in FP32. Keep that approximate agreement separate from the two exact recoveries of the unchanged model and factual logits.

The six-thread CPU job took 776.80 seconds and peaked at 20,859,176 KiB. The recorded arrays occupied 32,089,362 bytes during the run. No factual score under an active correction, free-running accuracy, benefit from weight mutation or serving advantage was measured. No reserved cases were read. Reproduce the table with `python3 -B shear_report.py shear01`.
