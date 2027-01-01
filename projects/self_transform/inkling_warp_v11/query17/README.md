# A query edit did not learn the two counting tasks

Moving the first of two rank-four adapters from the layer 17 attention output to its query failed the [fit and site tests](DESIGN.doc.jsonl). All results here are development observations on Inkling 2 Mini. Both the query and output alternatives kept the same layer 23 site, 43,008 parameters, 48 fitting decisions, SVD initialization rule and 25 optimizer updates. The two comparisons use the same three recurrent invocations.

| Report | Ordered training pairs at output → query /24 | Complete assessment pairs at output → query /16 | Stronger alternative /16 |
|---|---:|---:|---|
| One subject | 20 → 11 | 6 → 0 | 9 with separate fact questions and code |
| Two subjects | 11 → 12 | 0 → 1 | 8 with the role rewrite and a text classifier |

On two subjects the query fit corrected 15 wrong decisions and broke 14 right ones. Reporting the one-item gain alone would hide that turnover. Keeping just the query component of the joint fit corrected one and broke none. On one subject, keeping just the final output component already accounts for the drop from 15 to 8 correct unrelated probes. Removing a component after joint fitting answers a different question from refitting without it.

Converting the query matrix itself to a row grid changed no binary decisions. Merging the compact byte factors on that grid changed one two-subject answer relative to the live unmerged model, losing its only complete pair. Both inverse applications restored every starting quantized code, row scale and expanded compute value exactly. The 32 assessment gaps and 16 probe gaps replayed identically per task. Verified CPU reversal took 59.85 and 60.04 ms on single measurements including refreshed views and hashes.

The [tables](TABLES.doc.jsonl) give every arm and its costs. The [replay instructions](REPLAY.doc.jsonl) cover fitting, independent scoring and corruption tests. Further comparisons in the locked order are conditional on their output runs. This failure does not identify a uniquely responsible attention operation or settle the capacity of other training recipes.
