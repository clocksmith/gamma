# Did recurrent training learn the five decision rules?

**No run reached both targets on its own training examples.** We trained ten adapters in total, two on each of five public development groups that passed the individual headroom checks. Each adapter has rank four at layers 17 and 23. The former uses the same edited weights on all three recurrent passes. No blind panel qualified or opened.

We had previously stopped some training runs after just three updates. This time both schedules received 25 full-batch Adam steps through all affected layers of Inkling. All 160 unedited validation margins reproduced exactly. We compared ordinary zero-output initialization with initialization along a rank-four approximation to the gradient. The schedules also differ in learning rate, decay and the extra initial gradient calculation. This comparison cannot isolate the effect of initialization.

| Development task | Best ordered training pairs of 24 | Lowest training loss | Best complete validation pairs of 16 at zero | Best after fitting an offset |
| --- | ---: | ---: | ---: | ---: |
| One subject, exactly two | 20 | 0.587 | 6 | 5 |
| Two subjects, exactly two | 11 | 0.694 | 3 | 4 |
| One subject, amendments | 20 | 0.574 | 1 | 8 |
| Two subjects, amendments | 15 | 0.691 | 3 | 5 |
| Two subjects, disagreement | 19 | 0.628 | 5 | 10 |

Each column shows the better individual result of two schedules on that measure. The fit requirement was loss below 0.35 **and** 22 correctly ordered training pairs. A complete pair requires both answers to be correct. Correct ordering alone only places the positive above the negative.

## What changed

The gradient start made its first loss worse on every group. It still learned a useful ordering on single-subject amendments. The unedited model ordered 6 of 16 validation pairs and the adapter ordered 13. Applying a single offset computed from its fitting scores and known label balance moved the number of complete pairs from 1 to 8, compared with 4 for eight demonstrations. That offset cannot improve the ordering. At the original threshold, only one pair was complete.

Two subjects changed the comparison. For disagreement, marking the requested subject in text and training a lexical classifier gave 27 correct answers of 32 and 13 complete pairs. The gradient-start adapter after its offset reached 24 and 10. On single-subject exactly two, the more costly separate fact reader and hand-coded rule also beat both adapters. The [decision table](TABLES.doc.jsonl) reports every endpoint, including the weak ones.

These fits are useful comparators for measuring how a given set of decisions survives integer conversion and switching. They cannot establish that an edit surpasses a successful learned rule. The five groups are selected development data. Neither these observations nor looking at possible [calibrations](../frontier/PLAN.doc.jsonl) permits opening the independent sets.

[Fixed comparison](PLAN.doc.jsonl) · [Model replay](REPLAY.doc.jsonl) · [Raw updates and trained factors](runs/) · [Independent scorer](score_duel.py) · [All decisions](results.jsonl) · [Record-level verdict](verdict.json)

Run `bash verify.sh` to reconstruct the pooled logs and recompute the decision tables. Set `WITH_TENSORS=1` to verify each gradient, timing and factor receipt from the saved traces and run the small-model checks. Full forward and training replay requires the provisioned checkpoint. The process paused between development receipts and resumed without refitting any completed group. Group timers measure active runs.
