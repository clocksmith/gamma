# A finite least-disturbance inverse

Use the [preimage definition](../native_phase/PROOF.md). All variables below are determined from the ordinary merged row and the known displacements. Free positions admit a unique source even with an unknown low bit. Other positions stay ordinary, so the decoder recovers these same variables from the active row. Encode the mixed-radix index of the original row among its K possible starts. Zero denotes the first one. No empirical distribution is needed.

## Exact objective

Let e = max(0, E − 1), where E is the magnitude exponent field of a binary16 word. The separation of the two values in a bin is 2^(−24+e), also for subnormals. The fixed high bits include the sign and the exponent. Flipping the final bit costs 4^e in units of 2^(−48) squared change, as there is no carry into another bin. A quarter turn exchanging the two values costs twice that. Either sign of zero is an ordinary distinct word. Code paired assignments in double units and single flips in single units.

Write Pₑ(X) for the product, over bins with that exponent, of

    Σⱼ binom(l,j) binom(h,j) X^j

for l and h eligible copies with low bit zero and one. This is the same count as before, now grouped by cost. A fixed disjoint matching replaces the product with (1+X)^n, n = Σ min(l,h) in this group. It is maximal because each member of a pair is used once and only opposite low bits can visibly move. No arrangement of a matching made independently of the source index can give more choices at any cost. Independent bits use (1+X)^n for all n eligible entries of that exponent, even those in one-sided bins.

The coefficient of X^c in ∏ₑ Pₑ(X^(4^e)) is the number of assignments with exactly cost c. A cumulative total below K cannot encode every source. Taking the first K assignments by cost attains the smallest feasible worst-case cost. It minimizes mean cost for uniform sources and every quantile of the resulting uniform cost distribution. Uniformity is not assumed of actual data. Recomputing capacities on all positions, even if their starting origins are ambiguous, gives a lower bound because this relaxation removes the requirement to tell different ordinary rows apart.

For any particular decoded row r the maximum absolute dot product perturbation over the Euclidean unit ball equals the Euclidean norm of its difference vector from ordinary merging. For the whole matrix, maximizing the infinity norm of the output gives exactly the largest row norm. For separate per-row encoders the worst-case Frobenius error is obtained by combining independently most costly ranks in all rows. The argument does not extend to borrowing capacity across rows, extra side information or a different alphabet. There is no claim regarding the distribution of hidden states, answers, optimality of physical error against the **unrounded** target, or changing a constraint to benefit the method.

## Tie order and decoding

Use increasing exact cost. At fixed cost, process exponents from largest to smallest, preferring fewer exchanges in the current exponent. For a fixed number, the choice among lower exponents varies fastest. Within a single exponent use the [previous bin and subset order](../native_phase/PROOF.md) for the given cardinality. Single bits use stable unsigned magnitude order. For fixed pairs use the first zero with the first one and so on in each bin. Bad ranks and invalid matchings fail before any live write.

Use integer cumulative counts through budget c. At exponent e multiply each coefficient at j by the lower-group count through c − j 4^e and add. A negative budget admits zero assignments. Exact-cost counts subtract successive cumulative counts. The independent audit uses the opposite order, taking the lowest cost first and dividing the remaining budget by four with floor. Within an exponent that audit packs a truncated polynomial into a single integer with certified separation of its coefficients.
