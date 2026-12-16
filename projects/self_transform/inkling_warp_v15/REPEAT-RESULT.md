# The output correction lost a protected answer on its third fit

A 13,876-byte program operating on the last hidden vector solved 15, 16 and 15 of the 16 coding tasks, but retained only **14 of 15** factual answers in the last grouping. The [frozen rule](REPEAT.md) requires all 15 in every grouping. Stop this route to autonomous selection. The [earlier attention family](BREADTH-RESULT.md) remains the only independent placement passing these screens.

[Measurements](REPEAT-TABLE.md) · [First fit](TAPE-RESULT.md) · [Two more groupings](receipts/repeat01.jsonl)

The fit order changed which requests trained together. The initialization, epoch shuffle of batch positions and validation features stayed fixed. The best grouping passed every function and kept all facts. The last grouping fixed star relative to the first but failed the syntax check on cliff and changed keep-08. Fourteen functions passed in all three fits. Choosing the best grouping after grading would bypass the requirement.

The last fit had a lower validation token loss than the perfect grouping, 0.08067 versus 0.08720. Its RMS change across factual logits was 1.801 rather than 1.407. Neither comparison identifies a cause of the loss. Active behavior can fail even when every model and factual digest returns exactly after removal.

These repetitions took an additional 614.68 seconds on one CPU worker. The result stops the proposed [selector](ELIGIBILITY.md) before the classifier. The [assistant-call experiment](DECISIONS.md) addresses a different question about target weighting and stage-dependent corrections. It cannot retroactively qualify this recipe. All evaluations used known development data.

Run python3 -B repeat_report.py tape02 repeat01 to compare the three fits using their packet hashes, order records, factual results and execution scores.
