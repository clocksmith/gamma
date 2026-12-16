# One ordinary calibration served both specialists and cached examples on CPU

**Selecting half the experts per layer with the unmodified model preserved 16/16 complete functions under all three programs.** With four examples the entire prediction file matched the full model even though 12.88% of the active expert choices during continuation fell outside the set. One shared layout is enough to advance to a [physical GPU check](PARTITION.md) on this panel. These results give no advantage to specialist-specific calibration.

[All six comparisons](TRANSFER-TABLE.md) · [Decision fixed before the run](TRANSFER.md) · [Chosen 424-byte profile](receipts/transfer01_plain.bin) · [Completed worker events](receipts/transfer01.jsonl)

## How much actually differed?

Both calibrations saw the same 16 fitting pairs, including answer tokens. The ordinary model contributed 1,676 positions in 73.98 seconds. The two profiles share 1,459 of 1,536 layer-specific expert identities and 94.50% of their stored bytes. Each selects 7,835,222,016 expert bytes. Both still require the entire checkpoint to process the request.

* The scheduled attention edit produced identical files with either profile. Both changed field relative to unrestricted execution.
* Four examples changed cloud with the specialist profile. The ordinary profile preserved even the output bytes.
* The fresh attention program changed four texts with the ordinary profile and eight with its own. Both versions passed all 324 inputs per function.

The overlap is measured against the eight experts the full router would have chosen **at that arm's own current state**. It does not establish that the later internal states equal those of the unrestricted model. The old 15 factual answers and all first output logits matched under each corresponding program. The factual measurements precede all restrictions. [Longer continuations](TRIPLES.md) test a different question.

## Recovery and cost

The successful repeat used one resident checkpoint and six threads for 1,055.58 seconds. It includes five new generations of the full panel and reuses the [fresh program's original observation](RESIDENT-RESULT.md). Every completed treatment restored the whole-model and factual probe digests. No data were physically moved between tiers in this CPU experiment.

Two earlier attempts stopped before any generation. The [setup records and correction](TRANSFER-CHECK.md) preserve the missing dependency lists and the truncated baseline digest. The corrected run recreated the interrupted calibration packet byte for byte. Verify TRANSFER-RESULT.sha256, the dependent manifests and run python3 -B transfer_report.py transfer01. These are open development results. No blind set was used.
