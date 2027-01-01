# A limit on pure phase changes in the original weight pairs

**A four-bit rank-eight approximation was closer to the merged adapters than any continuous rotation of the same adjacent pairs, on all nine releases.** It was also closer than our bound for a single integer Q14 rotation on **five** of them. The stronger [integer test](PLAN.doc.jsonl) required all nine and did not pass. On four releases that calculation leaves the integer question open.

[Proof](BOUND.doc.jsonl) · [All measurements and exceptions](TABLES.doc.jsonl) · [Independent score](judge.py) · [Reproduction](REPLAY.doc.jsonl)

## What the angle cannot do

Take a starting pair of weights as a complex number. A rotation changes its direction while leaving its length fixed. Even if we know the exact desired pair and can choose each angle independently, the distance to that pair is at least the absolute change in length. Alignment attains this lower bound. A radius-dependent phase obeys the same restriction. Real-valued rotations repeated on the same pairs cannot escape it.

For each of nine public adapters we compared against the integer change from merging its complete factors directly. The primary diagnostic pooled squared distances across thirteen additional output projections on the same model. Each matrix contains 3,538,944 pairs. The best possible continuous relative norm error fell between **70.6% and 70.8%** on every release. The four-bit program achieved 22.83% to 64.24%. This error concerns the **update**, with no division by the much larger starting weights. Gains shared over 64 pairs leave much the same continuous limit. With a final rounding allowance the fixed control still beats that gain bound on eight releases.

The continuous result is exact up to the published integer enclosures. A rounded shear can also change length. Allowing a conservative 25/8 codes of drift per pair for one Q14 rotation ruled out matching four-bit rank eight on five releases. With four rotations the count fell to three. No feasibility follows where the bound is inconclusive. A change of partners, an unconstrained translation or a nonlinear scalar shear that changes length falls outside this argument.

## Where pairing did help

We also tested the earlier 21,760-byte factor codes against the unrounded targets. The adaptive code with a phase alphabet and a fitted head turn had smaller pooled error than the corresponding vector code in all seven publisher groups. Three cleared the specified 1% reduction. Moving the turn onto the live cells instead of transforming the decoded field increased error in every publisher group. This new test cannot change the [earlier decision](../complex_budget/README.md).

Across all twenty projections, five concrete programs per public update restored their original codes and scales in **900 of 900** tests. The direct reference digests matched all 180 original full-model targets and there were 324 matching earlier deployments. The projection study took 903.8 seconds on one Mac CPU thread including acquisition. Median verified inverse time was 43.62 ms for a single projection with the phase applied to the field, compared with 115.70 ms for its live counterpart. Model inference, quality of answers and recovery of the checkpoint's earlier floating-point bytes were not tested. These are limits on approximating known adapter matrices by a particular family of edits.
