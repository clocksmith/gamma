# Can a native reversible merge minimize the disturbance of the deployed projection?

The [earlier test](../native_phase/README.md) optimized changed-word count for a fixed row histogram. Direct binary coding moved many more words and caused less physical disturbance. Change the objective. Is ranking all assignments by numerical cost materially better than choosing a fixed set of one-to-one exchanges, when **both** get optimal cost ordering? Can we attain a worst-case optimum even against encoders allowed to change ambiguous cells?

## Frozen population

Use both layer 17 and layer 23 in all groups. Do not filter individual results.

* New numerical target for this test. Include every public query projection in the [nine pinned attention-only releases](../peft_check/results.json). The first release has no queries. This gives eight adapters and 16 matrices of 3,072 by 2,304. These weights have been used in integer runtime tests. We have not used their native row assignment costs to design this test.
* Development replications. Use the same 18 public output projections and 8 locally trained output projections as in the earlier test. Compare the original merge and controls to their archived active-state hashes. Each is 2,304 by 3,072. The local factors were learned with task loss on the two single-subject policies.
* Use the original factors, precision, scales, fixed-order double sum and exact 8,704-word source alphabet of that study. Charge all factors, metadata, preparation and transient buffers. The starting bytes are converted binary16. No reversible recovery of the source BF16 data is asserted. No held-out decisions or model inference enter this numerical experiment.

## Primary loss and controls

For each row measure the squared distance from **ordinary rounded binary16 merging**, in physical weight units. Its square root is exactly the largest absolute change of that output component over inputs of Euclidean norm at most one. Aggregate the squared perturbations within each of the three groups. Also give the maximum row norm for each matrix, change count, relative error against the unrounded displacement and elapsed time with full verification. Preserve every upper 15 bits and each row's histogram. The decoder must work using the active weights and unmodified factors alone. No retrospective choice of case, assignment tie rule or favorable metric.

1. Compare ordinary merging with the exact externally packed preimage index. It has zero disturbance.
2. Reuse direct binary fixed pairs, subset-ranked fixed pairs and arbitrary pairings ranked by number of affected words. Reuse the unrestricted single-bit control.
3. Optimize actual squared change using the **maximal disjoint set** of fixed pairs, with one member of each low-bit kind within each bin. Rank all its subsets by physical cost. This allows any choice of disjoint pairs fixed per ordinary row, all factors and the ordinary merge, independent of the hidden source index. Compare it to allowing **all** assignments by cost. Use the same exact expression and tie rule for both. A swap gives the same result as the quarter turn. No trigonometric advantage is claimed.
4. Allow every individual free bit to flip independently with physical cost ordering. This relaxes histogram preservation. Also calculate the capacity limit allowing changes on every position, even ambiguous ones, still keeping the histogram. Give disjoint pairs that same relaxation in the lower bound for the restricted family.
5. Independently recompute the counts from anonymized bin sizes and costs. Exhaustively compare all assignments of small rows with direct enumeration before the large measurement.

## Falsifiers

* Require every full-row inverse to fit and all 42 exact returns for the new method, zero separate index, identical upper bits, exact row histograms and no more than a 1% increase in error norm relative to ordinary rounding at any site. A rejected matrix is a failure, never a speedup.
* The new ordering must reduce pooled squared disturbance by at least half versus the earlier unrestricted pairings and by at least 10% versus direct binary in **each** group, on the actual checkpoint members. Attribution to free choice of partners additionally requires at least a 10% reduction versus cost-ordered disjoint pairs in each group. Count strict per-matrix wins, ties and losses. A gain only against the old word-count ordering establishes an objective mismatch.
* Require the all-position lower bound on worst-case row cost to coincide with the free-cell solution on at least 99% of ambiguous rows in each group. Report the exact number of rows on which the constructive unrestricted solution strictly beats even the disjoint lower bound. The full class of starts compatible with each ordinary row defines this minimax statement. No claims of uniformity of checkpoint origins.
* The least demanding alternative with an external index, the relaxed histogram alternative, preparation time and any slower recovery stay visible even if all gates pass. This experiment cannot promote the decision or model-selection claim. No statistical inference on related checkpoints.

Freeze code and operator, including tie order, before reading the new numerical results. Only pinned public model data, no third-party executable code and no weight files written. One low-priority CPU thread on the Mac for at most two hours including retrieval. A separate CPU may stream the four projections from the provisioned model with validation of its manifest. A failed data transfer can be retried without a change to the operator.
