# Exact maximum for one adjacent movement per pair

An admissible projection holds binary16 numbers. Only consecutive groups of words of the same sign, with the same BF16 rounding and a known group boundary, are paired. Each location has either two or three possible ordinal values. Order the pair so the second has three. Let x and y index these intervals from zero. A move changes at most one index by one and remains in its interval. This gives a 2 by 3 or 3 by 3 rectangular grid of states with a closed neighborhood at each initial point.

The requirement here is **uniform**. Each program symbol must be recoverable given the final pair and the interval identities, for every starting point of this grid. Neither decoder nor carrier locations can depend on the unobserved starting offsets. This does not assume the actual checkpoint visits every corner. Adaptive choice of the pairs based on hidden values, larger joint moves, relaxing numerical fidelity, or an external side stream changes the premise.

## Upper bound and construction

At a corner there are at most three possible observations, including no move. Even a joint decoder across P specified pairs can carry at most 3 to the power P choices if all initial corner combinations must be served. The count is exact.

Let w be a complex cube root of unity other than one. Decode the index of

    w times (w to the power y−1)                     if x is even
    w times conjugate(w to the power y−1)          if x is odd.

The rows of the resulting table alternate between 0 1 2 and 2 1 0. At a middle column, staying or changing y in either direction supplies all three labels. At either end, staying gives an extreme label, one step inward gives 1, and changing x gives the opposite extreme. At least one such step in x exists. The product construction achieves the bound for all P. In implementation the calculation is the exact integer 1 + (−1)^x (y−1). It needs no floating arithmetic. The turn describes a phase of the **symbol**. The two physical coordinates take one adjacent step at most.

This is a domatic partition of a rectangular grid, a known graph problem. [Proposition 3 of Domatic number of graph products](https://jma.prz.edu.pl/fcp/gGBUKOQtTKlQhbx08SlkTUQJQX2o8DAoHNiwFE1xVS3RBG1gnBVcoFW8SETZKHg/26/sdudek%40prz.edu.pl/jma-_archiwum/jma_30_2008_pelna_wersja.pdf#page=69) records the classification for products of paths. We claim no new domatic number and no invention of complex conjugation. The [finite audit](color.py) checks a stronger local fact for the two small grids used here. Up to relabeling and exchanging equal axes the optimal coloring is unique. All lookup-table realizations of it match.

## Which independence assumption costs information?

Suppose a three-symbol decoder is u(x)+v(y) modulo 3, with **arbitrary functions** u,v. At one corner its two forward differences must be +1 and −1 modulo 3, in some order. Reverse the names of the two nonzero residues if needed. Write +1 for the horizontal difference. Every point on the top edge has the same sole inward vertical difference −1, and thus needs a horizontal neighbor with difference +1. Arriving from the left with +1 means the left neighbor now supplies only −1. Induction forces +1 at each step to the right, which fails at the last point. This excludes every such additive decoder, even after relabeling. Parity on one axis works for two symbols.

The contrast is between separable modular scores and conditional conjugation under this communication contract. It does not exclude arbitrary nonlinear functions, a scheme spanning many different grids whose decoder is additive over a larger group, or compression that changes the symbol stream. It says nothing about the expressivity of a LoRA in a transformer. The rank of its weight update is unrelated to the additive score in this argument.

## Restoration

The local alphabet alone does not make the operation injective. Both factor bytes and an index over compatible model starts must be recovered. Declare the groups before each movement. After recovering the factors, a decoder knows the exact displacement for any enabled subset and the ordinary group of each cell. The eligible original words are exactly the converted BF16 starting words that map into that group. A mixed-radix index, with the known list lengths as radices, distinguishes every such source. Keep this index and all framing within the counted symbols. Recomputing the whole ordinary result from the recovered state makes every transition a deterministic function of a common base and mask. Hash checks verify the implementation and do not supply a missing digit.
