# A text index already routes 435 of 448 new development requests

The best lexical index achieved **97.10%** with 64 examples per intent. Even a perfect specialist would gain just 2.90 points. Close the ten-point quality comparison on this workload before fitting a model.

[Full comparison](INDEX-TABLE.md) · [Study fixed before the split](INTENTS.md) · [Sparse confusion matrices and provenance](receipts/index01.json)

Four examples per class supported 371 of 448 correct decisions. Eight supported 403. That leaves exactly 45 requests, the minimum integer gain for ten percentage points. A competing specialist would need to be perfect just to clear that observed effect size. With richer training, three of the 13 errors confused changing a credit limit with checking it. Neither a benchmark with less supervision nor a new label convention is justified by these counts.

No Inkling inference or adaptation was needed. One CPU thread on Mars reproduced the entire JSON output byte for byte on a second invocation. The development data come from the public CLINC150 training file with the [original attribution and split procedure](INTENTS.md). These categories are disjoint from the three prior selections. This screen says nothing about recognition of new domains, combinations in unmarked text, extraction of arguments or end-to-end service time.

Check INTENTS-RESULT.sha256 and run `python3 -B index_report.py`. The score table reconstructs from counts without the utterances.
