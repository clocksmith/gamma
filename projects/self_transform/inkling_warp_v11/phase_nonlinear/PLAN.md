# Does reading phase beat arbitrary decoding of parities?

The [earlier six-pair certificate](../phase_rate/PROOF.md) only settled linear and affine maps. A volume calculation left a lower bound of 2.75 changes per byte against any nonlinear parity map. The proposed phase code has mean 2.83314 with uniform trits and messages. Here we try to close that interval. There are no model calls, no blind data and no measurements of the current adapter experiment in this calculation.

This is mathematical development. We used exploratory counts of intersections, a small real-valued relaxation and preliminary arithmetic on the cardinalities to discover the candidate bound. It is neither an untouched conjecture nor a prospective accuracy test. Freeze the statement and checks before producing the exact certificate.

## Fixed target

Use six pairs of cells of dimensions two or three by three. Each pair allows changing at most one scalar by one legal step. A deterministic decoder sees only the twelve final low parities and must recover an arbitrary eight-bit label from every starting word. It can be any map, with no constraint on linearity, computation or table size. The encoder may inspect the full starting array. Prove a lower bound of **726/256** expected changes for independent uniform starting parities and a uniform byte. No claim of sharpness.

Check the old unmodified six-trit construction under a **common distribution of physical positions** giving uniform parities, even on unequal cell shapes. Fix each first index at 0 or 1 with equal chances. Fix each second index to 0, 1 or 2 with probabilities 1/4, 1/2 and 1/4. Draw independently across the twelve indices. Check all messages. Require its expected cost strictly below the parity bound. Also compare worst-start expected cost with a shared shift of six trits independent of the data. Charge that randomness. Separately report the worst case of the deterministic implementation. Do not infer dominance on every start, on compressed message streams, or over other observations of the coordinates. Check direct scalar changes when both axes may move.

## What would refute the argument?

* A pattern with two centers at distance at most four for which combined overlap across radii one through three is below 36.
* A single-center ball mismatch, any false pair count or a triple with a shared start but insufficient aggregate pair overlap at minimum distance five. Require an independent enumeration that does not use the combinatorial formula as its source of counts.
* A survivor cardinality or edge count escaping the stated integer inequalities. For all class sizes the bound must allow uneven partitions into 256 classes. No equal-size assumption. No heuristic solver.
* A different payload alphabet, failure to decode from any starting observation, or an expectation using different physical distributions in the head-to-head comparison.

One implementation will compute finite intersections, graph bounds and expected costs. A second will derive them by different counts, using exact integer arithmetic for every advertised comparison. No model or tensor recalculation required. Any failed test is reported before a revised mathematical statement. The algorithms and the proofs are the reproducible evidence.
