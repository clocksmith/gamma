# What should a reversible merge minimize?

**The cost of the bit mattered more than freedom to choose its partner.** On 42 actual Inkling 2 Mini projections the cost-ranked exchange restored every binary16 starting array. It reduced squared disturbance from ordinary rounding by 63–88% against the earlier minimum-word exchange. Against fixed pairs using the same cost function the reduction was 2–9%. This missed the 10% target in all three groups.

[Question and thresholds](PLAN.doc.jsonl) · [Derivation](PROOF.doc.jsonl) · [All matrices](TABLES.doc.jsonl) · [Independent count](count_again.py) · [Instructions](REPLAY.doc.jsonl)

## A different quantity

Earlier we counted how many entries must change to make a merge invertible while preserving all high bits and row histograms. Toggling a low bit in a small weight can be much cheaper than doing so in a large one. Each exponent step among normal numbers quadruples the squared cost. We ranked possible assignments by their actual squared distance from the ordinary rounded result. The square root of this distance within a row has a direct interpretation. It is the maximum change of that output coordinate over inputs of Euclidean norm at most one.

The 16 public query matrices were new to this numerical test. The 26 output matrices were replications and every common control reproduced its earlier digest. The full-precision factors were retained. The table shows reductions in **pooled squared distance to the ordinary merge** on the actual checkpoint, separately within each group. It is not a percentage gain in answers or accuracy.

| Projections | Matrices | Versus minimizing changed words | Versus direct binary | Versus optimized disjoint pairs |
| --- | ---: | ---: | ---: | ---: |
| Public queries | 16 | 62.5% | 21.9% | 2.0% |
| Public outputs | 18 | 86.5% | 31.2% | 3.4% |
| Locally trained outputs | 8 | 87.7% | 46.1% | 8.9% |

Against optimized disjoint pairs the exchange method won 22 matrices and tied 20. Changing the objective sometimes justified changing many more words. In the local group we changed 131,820 instead of 59,934. The largest increase in norm error relative to ordinary rounding, measured against the unrounded target, was 0.0792%. Across the eight procedures all 336 reversals succeeded. The starts were binary16 after BF16 conversion.

## What the proof can exclude

At 5,822 of 33,850 ambiguous rows, free assignment of partners has a worst-case cost strictly below a lower bound on **every** fixed matching, even one allowed access to ambiguous cells. This is a conditional separation for the whole set of compatible starts, requiring the partner list to be independent of the hidden rank. It does not depend on the distribution of initial values. On only 26,541 rows could we also certify optimality against the broader class allowed to change ambiguous cells. All three groups missed the 99% target for this stronger claim. The previous near-equality for word count did not carry over.

## The easier alternatives

The constraint is costly. Without preserving histograms, independently choosing the least expensive bits reduced squared disturbance by factors of 518 to 936 relative to the optimized exchange. External indexes needed only 1,986 bytes over the 16 query projections and preserved **every** ordinary word. Their median verified undo took 747 ms per query projection versus 815 ms with exchanges. A quarter turn inside a bin is a swap. Nothing in this result establishes a unique advantage of trigonometry or over retaining the index externally.

The new ranking procedure adds 7,113 source bytes in energy.py to the earlier scanner, arithmetic and combinatorial decoders. The 3,565 bytes in observations.py include method selection and the audit. These sizes exclude compilation, standard libraries, Python, NumPy and the model. [Resource accounting](TABLES.doc.jsonl) includes preparation, elapsed times, workspace and measured peak process memory. No inference is executed and no decision gate changes.
