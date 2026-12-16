# What does a word gain from seeing the rest of the request?

**Can Inkling locate the arguments if each word is available again after the user finishes speaking?** The [earlier probe](READ-RESULT.md) reads a word when the rest of the request is still invisible. The new probe appends the exact user tokens after the answer marker, with **no** labels. It reads every original word at the same subtoken on both visits. This is a controlled forced copy, never a model prediction or a hidden reference answer.

## Stop on support

Only the first 16 groups of the [frozen reading layout](READ.md) go through Inkling. They contain all 256 open fitting requests. The original prompt trees cost 3,801 distinct positions and adding the copied utterances takes that to 6,008, with at most 429 in one batch. The four-fold split holds out two examples per action, following [the earlier comparison](READ-FOLDS-RESULT.md). All 128 open evaluation requests stay outside fitting and scoring. No reserve data.

Capture the ordinary block-six and final word vectors, and the same vectors on the copied words. Store both in BF16. Verify node order and alignment by the token sequence and the causal path. Save the input hash before storage and the original FP32 reference hash on each batch. Report any mismatch since using a larger tree can change floating-point evaluation. Verify model and factual logit hashes on removal.

For each depth separately, fit the same [linked structured estimator](RANGES.md) on the original vector, the second reading, and the second minus the original. The difference asks whether the word's change in context supplies enough information even after subtracting its original representation. Use the same end-of-question vector in all three cases. The estimator also uses the mean of the chosen word vectors for the action. Give the correct broad desk to every method as before. No model training, choice by domain or changed scoring.

An improvement must be at least 26 complete answers over the original at the same depth, across the four folds, with at least 160 right in total. These are screening counts on reused data. If no variant passes, do not read the copies on the 128 requests or try to compress this readout. If several pass, pick the highest score then the earliest depth then the ordinary second reading. A study on 128 inputs would still have to pay the extra input cost, beat strong controls and respect the 16 KiB budget for a compact program. Neither language modeling quality nor wall time follows from these fitting results.

## Recount

Rebuild reading.in as in READ.md. Under the six-thread CPU environment, use python3 -Bu echo_words.py reading.in OUT alongside read01. Cap at 30 minutes, 52 GiB peak and 44 MiB output. Capture events.jsonl in OUT and store it as receipts/RUN.jsonl. On the grading host run python3 -B echo_evaluate.py OPEN_DIRECTORY FEATURES OUT in two fresh processes, one numerical thread, under six minutes each. The full fold grades must match byte for byte. Save as receipts/RUN.folds.json. Use python3 -B echo_report.py RUN to reproduce the table. Do not publish raw activations, utterances or keys.
