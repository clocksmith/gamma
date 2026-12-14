# Why a finite optimum here covers arbitrary decoders

Let t of four coordinates have positions 0, 1, 2. The other coordinates have positions 0, 1. Moving costs one per changed coordinate. A change of two is forbidden. A decoder must give a single label at each final point. At each starting point the encoder must be able to deliver any of sixteen labels. It can use all four positions and the entire decoder. There is no external state telling the decoder which point the encoder started from. The cost is minimized for a uniform requested label independent of the starting point. We consider two product laws on starting points. Both have fair binary coordinates. Every ternary coordinate is uniform in U, or has probabilities (1/4, 1/2, 1/4) in M.

The decoder alone need not be invertible. Multiple legal starts can send the same label to the same point. This is a coding problem for one part of a reversible program. An installation needs separate information for the inverse of the rounded weight update. An auxiliary index must be counted in the payload.

## Corners determine the search

Consider starts with no middle ternary positions. Every such start can reach exactly 16 points and all must have different labels. Therefore 16 labels are optimal for guaranteed cardinality. In particular allowing a missing decoder output or a second copy of one label at a corner cannot improve the minimum at this rate. Every physical point is reachable from some corner.

For a final point v, replace each middle 1 on a ternary axis by a wildcard. Keep all its outer ternary coordinates and ignore its binary coordinates. This describes exactly the ternary corners that can reach v. Each member v of one label's inverse image contributes one such subcube. The subcubes from a single class tile the t-dimensional Boolean cube, covering every corner exactly once. Conversely, any partition of the physical points into sixteen classes of this type is a decoder. At any interior start choose 0 or 2 for each middle index to obtain a corner. Every destination reachable from that corner remains reachable from the original start, which proves sufficiency.

We enumerate one class at a time. In [classes.py](classes.py) take the first still uncovered corner, try every point compatible with it whose entire subcube remains available, remove that subcube and recurse. This lists each class exactly once because the point covering the selected corner is unique. The second implementation [recount.py](recount.py) partitions the ternary corners first and fills binary labels separately. The binary coordinates affect cost even though they do not restrict which corner is covered.

## A lower bound and a matching upper bound

Class C has profile p with p[j] members having j middle indices. Consequently

    sum_j 2^j p[j] = 2^t.

The total required profile of all sixteen classes is

    H[j] = binomial(t, j) 2^(4-j).

Take the cost of one class to be the sum, over starts, of the minimum number of changes to one of its reachable members. Weight each start by one for U and by 2 to the number of its middle ternary coordinates for M. For each profile compute the smallest possible single-class cost c[p] separately for each distribution. The first implementation counts omitted balls of radii 0, 1, 2 and 3. The second explicitly minimizes distances among legal destinations.

For a remaining total profile R, solve

    F(0) = 0
    F(R) = min over p <= R of c[p] + F(R-p).

Here the inequality is componentwise. The first equality for p forces exactly sixteen classes at R = H. At a nonzero state we may require p to contain a member of the highest remaining middle count, since the order of summation is free. One implementation uses this reduction. The second builds profile totals forward in exactly sixteen rounds.

This relaxation allows two classes to overlap. Consequently F(H) is a **lower** bound on the unnormalized cost for every possible decoder, including those without an algebraic description. To prove equality search for a partition by the minimizing profiles and classes. The proof of the upper bound needs only one concrete decoder. Verify each physical point, start, requested label, legal destination and numerical total explicitly. Equality to F(H) closes the proof even if the search skipped many other partitions. Neither uniqueness nor an optimum for longer messages follows. Independent randomness shared by the encoder and decoder cannot help expected cost, since one may condition on the random draw.

Divide by 16 times the total start mass. The denominators are 16 times 2^(4−t) times 3^t for U, and 16 times 2^(4−t) times 4^t for M.

## Which function classes suffice?

* A decoder observing only the four low parities must assign a different label to each of the sixteen observations. Its average number of changes is exactly two for every start. One may label these parities by any permutation.
* Two separate two-coordinate decoders must each transmit four labels to reach the total rate. For each pair the four low-corner destinations can be labeled in fixed order. We enumerate every assignment at the other points, then try every allocation of the ternary axes between the pairs. The independent program solves each two-position partition directly. No linearity assumption is made within a pair.
* The additive alternatives sum one contribution per coordinate in a finite abelian group of order 16. The five direct products of cyclic groups have part sizes (16), (8,2), (4,4), (4,2,2) and (2,2,2,2). A single-generator contribution at each axis uses one element raised to the position index. The stronger family permits arbitrary contributions, one per position. An arbitrary final label permutation is immaterial. With a uniform request it does not affect expected cost.
* The ordered alternative multiplies pairs of fourth roots using [this conjugation law](PRODUCT.md). In phase exponents modulo four use (a,b)(c,d) = (a+c, b+(-1)^a d). Associativity follows from (-1)^(a+c) = (-1)^a (-1)^c. The identity is (0,0) and inversion sends (a,b) to (-a, -(-1)^a b). The ordered law can change if the factors are exchanged. We consider every placement of the ternary coordinates. Equality between any two equal-width factors' distributions makes further relabeling unnecessary. The other noncommutative groups of order 16 are outside this restricted comparison.

Choose index 1 as the reference contribution for a ternary coordinate and 0 for a binary one. For any group we may normalize all four reference contributions to identity. Write f_i(x) = h_i(x) b_i, with b_i the fixed reference value. Move these b's to the right by conjugating h_i by the product of all preceding b's. The final fixed right factor simply permutes labels. In the power family the two outer contributions at a ternary coordinate must be mutual inverses, and conjugation preserves this constraint. Conversely every normalized list satisfying it is a power code up to a final relabeling, by choosing the original generators successively in the inverse conjugation frames.

[products.cpp](products.cpp) enumerates nonidentity contributions added one coordinate at a time. For every corner of the preceding ternary axes let S be the set of distinct partial products reachable from it. Appending an endpoint contribution h requires S and S h to be disjoint. Any collision persists with identical later contributions. Test this for every choice of endpoint and preceding corner. After four axes this is both necessary and sufficient. Either labeling direction of a ternary coordinate gives the same cost under both laws. Calls using distinct endpoint values count both orders and evaluate one. The unit tests of optimality are the exact counts and constructive witnesses in the records.

[cross_group.py](cross_group.py) instead fixes the first corner. Its reachable products must be a permutation of the group. Relabel by the subset giving each product, then transport the group law through that bijection. Count the multiplicity of each transported law. In these labels the four first generators are 1, 2, 4, 8. Try all choices of the remaining endpoints consistent with all mixed-corner permutations. Recompute the two costs of each feasible map from the independently calculated single-class prices. Verify each generator witness from the first program and both exact counts. Report the two optima separately even if their minimizing generators differ.

## Interpretation

A four-bit output label j can be written as the two phases i^(j mod 4), i^floor(j/4). A general function of the four input positions can correct two ordinary pair phases by conditional rotations to these two outputs. This re-expression adds no restriction. The comparison of the two actual product laws, the independent pairs and the unrestricted function determines which dependencies matter. It is possible for a table to win even if the particular noncommutative product never helps. No result here identifies a hardware advantage, a better adapter, or a general bound on longer-range coding.
