# A movement lower bound for all parity observers

## Statement

Group twelve binary16 positions into six disjoint pairs. Each pair has a rectangular set of positions within its two intervals, with sizes 2 by 3 or 3 by 3. The coordinates start at index zero. Staying costs zero. Taking one step on one axis costs one. Changing both or taking more than one step in a pair is forbidden. Distances within different pairs add. We are comparing movements relative to the ordinary half-precision merge. These constraints say nothing about how far the original model was from that merge.

The encoder must store an arbitrary uniform byte at **every** start. A parity decoder is any function from the twelve final index parities to 256 labels. This includes nonlinear tables, all permutations, arbitrary off-line training, position-dependent functions at a fixed block, and any prior on the starting word. There is no side channel. Give the encoder the complete physical starting point and the decoder table. With independent uniform starting parities, every such encoder has expected cost at least **726/256**. This remains true with independent shared randomness by conditioning on the randomness. Randomized protocols are required to be zero error.

By contrast, a fixed conditional phase code costs **742579/262144** on the shared physical distribution below. With shared uniform translation of six trits its worst-start expectation over messages and the translation is **14687/5184**. Both are strictly smaller than the parity lower bound. Without the translation this particular code averages as much as **734/256** at its worst start. Our result does not assert pointwise superiority from every starting position.

## Count missed starts, including unequal message classes

Identify a parity word with a 12-bit vector grouped in six consecutive two-bit letters. Every needed single flip is possible, even at an endpoint of an interval. Let B_j(v) be the set of words obtained from v by changing at most j bits, at most one per letter. An XOR translation preserves this relation. Write V_j for the size. For j = 0, 1, 2, 3 the sizes are 1, 13, 73 and 233, from summing C(6,i) 2^i. Group all 4096 final words into the decoder's 256 nonempty classes. For a class S of m words define the overlap loss

    D(S) = sum over j from 0 through 3 of [m V_j − |union of B_j(v) over v in S|].

For a start x the movement to send label S is at least the number of radii j for which this union misses x. Summing that inequality over x gives at least

    4 · 4096 − 320 m + D(S).

The key estimate, independent of the partition, is

    D(S) ≥ 36 m − 224.                                     (1)

For m ≤ 6 positivity suffices. For m ≥ 20 the last ball alone gives 233m − 4096, which suffices. Begin with 7 to 19 words. While some two words have ordinary bit Hamming distance at most four, delete one of them. Removing any word decreases D by the sum over radii of the amounts that its balls overlapped the remaining union. The deleted word and its neighbor alone have total overlap at least 36. Thus one need only prove (1) on the r remaining words with minimum Hamming distance at least five.

All the local overlap values have tiny finite checks. In one pair let U, V mark the distances of a common starting letter from the two centers. At bit distances 0, 1 and 2 between these letters, the corresponding polynomials are

    1 + 2UV,    U + V,    2UV.

Multiply the six polynomials. Summing coefficients through degree j in both variables gives the radius-j intersection. There are just 28 possible multisets of factors. [The second check](cross.py) uses these products. [The first check](bound.py) directly intersects balls for all 4096 relative words.

## The graph of the surviving words

Join two of the r words if their bit distance is five or six. Write e for the number of edges. Append the parity of the twelve bits to each word and map binary symbols to signs. In these thirteen coordinates the dot product for an edge is one, while every nonedge gives at most minus three. The squared norm of the sum is at least 13 if r is odd and at least zero otherwise. Expanding it also gives an upper bound, hence

    13 · (r mod 2) ≤ 13r + 2e − 6 (C(r,2) − e) = 16r − 3r² + 8e.    (2)

Only balls of radius three can intersect. Their pair intersections occur exactly on edges. Let P be the sum of their sizes. The polynomial count above gives size 20 when the two words have both bits different in no letter, 12 when they do in one letter, and 8 otherwise. Thus P = 8e + X with X ≥ 0.

Let T count triples of balls with a common start, counted once for each such start. The second and third terms of inclusion-exclusion give

    D ≥ P − T.

Indeed, at a start contained in b ≥ 1 balls, b−1 ≥ C(b,2)−C(b,3). Translate a common start to zero. The three error sets are pairwise disjoint as sets of bits. A shared bit between two errors of weight at most three would imply distance at most four. The common start is therefore the coordinatewise majority of the three original words, so a given triple contributes at most once.

Every triple counted by T uses at most nine error bits. Each letter in which an edge differs in both bits consumes two error bits of the triple, one in each of two different error sets. No other edge can consume that letter. Thus the three edges together have at most four such occurrences. The sum of their intersection sizes is at least 32. To see this, a zero count already yields at least 20+8+8, and with three positive counts at least two are one. The excess over 3 times 8 is at least 8 per counted triangle. An edge is in at most r−2 triangles. Consequently

    8T ≤ (r−2) X.                                           (3)

There is one more bound. If M is the graph adjacency matrix with real eigenvalues λ, then

    6T ≤ tr(M³) = sum λ³ ≤ (sum λ²)^(3/2) = (2e)^(3/2).

Combining these inequalities eliminates X. For r ≤ 10, (3) gives T ≤ X. For larger r, X ≥ 8T/(r−2). In both cases

    D ≥ 8e − max(0, r−10) · floor((2e)^(3/2) / 6) / (r−2).

Take a ceiling as D is integral. For each r from 7 to 19, verify this expression over the integers e allowed by (2) and e ≤ C(r,2). The minima in order are

    48  64  112  144  194  225  281  319  373  409  463  501  547.

Every entry is at least 36r−224. This proves (1). The independent check works directly with the two necessary triangle inequalities for each possible intersection total. No graph classification, continuous solver or floating-point rounding is needed.

## From the bound to physical positions

Sum the four-radius inequality and (1) over all classes. Since their sizes sum to 4096, this gives at least

    256 (4 · 4096 − 224) − (320 − 36) 4096 = 2,973,696

moves over 4096 times 256 equally probable choices. Dividing gives 726/256. In particular some starting parity word has expected cost at least that large. The argument holds for every encoding of the byte including choices that inspect all the positions.

Use independent starts in each cell pair. Choose the first index x uniformly in {0,1} and y from {0,1,2} with probabilities (1/4, 1/2, 1/4). These twelve parities are jointly uniform. In a three-position first cell the mass at x = 0 may also be split between 0 and 2. Take the phase symbol to be

    s = 1 + (−1)^x (y−1).

It has distribution (1/4, 1/2, 1/4). If s is the middle symbol, both others are available by moving y. Otherwise moving y inward gives the middle and flipping x gives the other extreme. In complex notation the nonzero phase is conjugated when x is odd. No complex arithmetic is necessary to evaluate the function.

Use the [previous partition of six trits](../phase_rate/PROOF.md) into 217 triples and 39 pairs. For each start and target, choose a class member with the fewest different trits. Each difference costs exactly one physical step. The sum over 256 targets and 729 starting words, weighting each start by 2 to the power of its number of middle letters, is **2,970,316**. The weights sum to 4096. The difference is 3,380 movements divided by 4096 times 256. This is the comparison on exactly the same physical distribution without randomness.

For an adversarial start, an independent shared translation uniform in six trits makes the observed start uniform. Translate desired representatives back before encoding. This costs six trits of shared randomness, or log2(729) bits of entropy per block, unless a different sharing model is specified. Nothing makes the physical starts uniform in a real model. The earlier fixed code has a deterministic worst-start cost above our lower bound. We cannot infer a universal ordering for deployments from this comparison.

With both axes free, the [ordinary binary construction](../phase_bank/RELAX_RESULT.md) already reaches 708/256 on uniform messages. Neither a table reading the full coordinates nor coding across longer blocks is covered by the parity lower bound. This proof concerns the observed symbol and the allowed moves. It is independent of whether a model benefits from a weight edit.
