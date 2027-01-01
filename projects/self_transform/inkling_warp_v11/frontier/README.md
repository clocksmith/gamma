# Can any increasing calibration fix these LoRA predictions?

Even with both adapters and access to the answers, an increasing combination could complete at most **12 of the 16 two-subject disagreement pairs**. The role-marked lexical classifier completed 13. On one-subject exactly two the combined limit was 8 and separate fact extraction plus the known rule completed 9. Those alternatives use other evidence and can be more expensive. The limits specify what cannot be recovered from these two fixed scores alone.

On one-subject amendments, by contrast, the gradient-start adapter completed just one pair at zero and 8 after fitting an offset. A threshold chosen with all the validation labels could complete as many as 11. The second score cannot raise that particular ceiling. No threshold can impose an ordering the score lacks.

For each of the [five public development groups](../duel/README.md), the [proof](PLAN.doc.jsonl) reduces all possible increasing functions of the two scores to finite comparisons. Predicting YES for one positive can force other negatives to receive YES. Directed edges record those implications. A simultaneously completable set has no internal edges, a simultaneously orderable set has no directed cycle, and item accuracy has its own counting bound. Maxima need not share a calibration.

Run `bash verify.sh` here. The [solver](capacity.py) and [separate checker](verify_frontier.py) recompute maxima and certificates using only the Python standard library. [All counts](TABLES.doc.jsonl) are deliberately generous ceilings on these records. They neither estimate future accuracy nor limit a change to the backbone, a nonmonotone readout or an adapter trained with another recipe.
