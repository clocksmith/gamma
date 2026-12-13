# Does a nonmonotone rule force an additive model down to chance?

Only under additional assumptions. Consider a deliberately simple model. An oracle supplies the relevant facts, so extraction from language is perfect. Every case with the same facts gets the same score. Each fact contributes a fixed real coefficient, and one cutoff applies to everyone. The table gives **exact maxima on the 16 development pairs** for two separate objectives. It does not bound Inkling, whose representations can include interactions, other facts and wording.

| Task | Ordered | Complete at one threshold | Features supplied by the oracle |
|---|---:|---:|---|
| Disagreement | 8 | 8 | Two judgments of fault |
| Exactly two | 10 | 8 | Four consequences |
| Override | 16 | 16 | Verified, frozen, dual approval |
| Amendment parity | 9 | 9 | First to fourth amendment effective, absent events zero |

For disagreement, the four edges of the two-bit square occur equally often. Each coefficient should be positive on one edge and negative on the parallel edge. At most half the comparisons can be correct. Both weights equal to one and a cutoff of one half achieve the bound by treating either fault as sufficient. This proof needs balanced edges and fixed effects. With item-specific effects neither assumption follows from an XOR truth table.

For overrides the score verified minus frozen plus dual approval, with threshold one half, gives the correct answer on every cumulative tier. Nonmonotonicity in the tier number is compatible with a linear combination of distinct indicators.

## Certificate

A candidate subset of pairs can be strictly ordered if a common vector has positive inner product with each positive-minus-negative feature difference. To require complete decisions instead, append one to each input for the intercept. Use the augmented positive and the negated augmented negative as two separate constraints. A finite set of correct classifications with exact ties on the NO side can be made strict by decreasing the bias by less than the smallest positive margin.

[Proof objects](proofs.json) give one integer score attaining each stated maximum. To exclude larger subsets they give short lists of positive integer multiples of constraint rows that sum exactly to zero. If a common vector satisfied those strict constraints, its dot product with this sum would be both positive and zero. Each list therefore rules out all supersets of the listed pairs. The [checker](check.py) evaluates the eight witnesses and enumerates all 65,536 subsets of 16 pairs per objective, testing coverage by those contradictions. It uses integer arithmetic. The solver is outside this verification step.

From the v11 directory run `python3 -B geometry/check.py` and `python3 -B -m unittest geometry.test_check`. To search again in a fresh copy without an existing proofs.json use `bash geometry/run.sh` with SciPy. Alternative valid witnesses can differ. Labels and fact annotations are inputs to the checker. It does not prove a reading of the English. This supplementary analysis was frozen after inspecting text-only controls and has no authority to alter Gate 0.
