# The value correction alone solves 15 of 16 functions

One value correction per block matched the original Q/K/V score while reaching it on a different set of requests. Removing the other two components kept all 15 factual answers and reduced the RMS movement of the measured logits from 4.062 to 2.197. These are development results from restricting **one jointly trained packet**.

The [ranking fixed before new grades](RANK-RESULT.md) put recurrent Q/K/V first and values second. The two exchanged places. The six-mask Spearman correlation was **0.8804** with tied ranks. Values cover 113,246,208 of the 566,231,040 BF16 bytes that a full attention installation would change. This clears both [predeclared tests](BREADTH.md). These external corrections actually wrote zero checkpoint bytes. They used 48 corrections per generated token instead of 144, with all 48 block calls preserved. A count of corrections gives no latency result.

## Which answers changed?

The full program handled `signal` but got just 22 of 324 inputs right on `star`. Values alone passed the entire grid for `star`, while `signal` no longer parsed. A third text changed without affecting its score. Each of the other two single families produced zero native successes, even though an external translator could handle five query outputs and nine key outputs.

This is evidence for screening a short list of masks. The best of six passed here, the top predicted mask alone solved only 12, and one of the six outcomes (the outer control) was known from [Arm V](VISITS-RESULT.md). The masks overlap, and this exercise uses a learned direction. It cannot establish the cost or accuracy of predicting where to **train from scratch**. [Independent fits](SMALLFIT.md) address that distinction.

## Reproduction

[Full tables](BREADTH-A-TABLE.md) include the frozen order and reference. [Jupiter events](receipts/family01.jsonl) record six fresh decodes and recoveries on one checkpoint. The seventh row reuses the existing outer control exactly. The full attention control reproduced the archived prediction hash. Mars graded the [value outputs](receipts/family01_vonly.score.json) and all other generated arms with the same evaluator. Every arm restored the original model and factual logits. Run `python3 -B breadth_report.py --score` after checking BREADTH-A-RESULT.sha256. No blind input was used.
