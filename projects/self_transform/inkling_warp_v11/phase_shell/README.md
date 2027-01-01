# Quarter turns with a recoverable starting point

**A sharp result for two native weights and four commands.** Each possible starting state has four possible outputs, and every output must identify both the state and the command. We cap the absolute value of each BF16 weight below 1/256. For an arbitrary unit direction, allow the best command. How large a dot product can the code guarantee even for its least favorable direction?

Choose a legal complex point for each starting state. Multiply by a power of i, with two bits choosing the exponent. Take the points with largest radii, one per rotation orbit. This simultaneously maximizes the sums of the best j state guarantees for every j, over **all invertible encoders** of this size. The [proof](PROOF.doc.jsonl) also covers a choice of origin for the response measurement. This does not optimize the last score of a prefix separately. A sign flip and coordinate exchange implements the same choice. The novelty claim cannot rest on the use of complex numbers to express it.

## What the numbers say

On all 64 previously used Inkling 2 Mini output rows, the 22-bit state field was sufficient. This makes a separate [training and native execution test](../phase_head/PLAN.doc.jsonl) possible. The reservation inside each pair includes the original exponent information plus 16 literal sign and mantissa bits. The command itself costs another two bits. These 24 logical bits select a point in a 32-bit physical pair. The difference is not available as independent storage. At no point is discarding the original row permitted.

* For uniformly distributed states the mean guaranteed response is 0.51715 of the cap against 0.01688 for optimally prepared sign choices, a factor of **30.64**.
* On the actual state frequencies the fixed rotation assignment reaches **1.23 times** the mean of signs allowed an ideal reassignment at no charge. A matching ideal assignment raises this to **1.72 times**. The difference between the uniform and empirical comparisons comes largely from the ability to allocate the best addresses to the few states used.
* Both original hundredfold targets fail. A bound recorded before collection excluded them. The tests never used answers or labels. Neither task accuracy nor a serving advantage follows from the geometry.

The [locked scope](PLAN.doc.jsonl), [tables](TABLES.doc.jsonl), [exhaustive inverse count](measured.json), [finite cutoff certificates](bounds.json) and [replay instructions](REPLAY.doc.jsonl) distinguish inputs, guarantees and implementation costs.
