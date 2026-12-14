# The price of observing only parity

## What is revealed

A local unit is one pair of indices in the same invariant intervals as the [conditional code](../native_library/CAPACITY.md). One move can leave this pair unchanged or step once along one coordinate, within the allowed interval. Each axis has at least two values. A receiver that observes only the two parities sees a member of a four-letter alphabet. For any starting pair, exactly three letters are available. The fourth, which would require both parities to change, is forbidden. Each of the four letters can be forbidden. This remains true even if one of the axes has three values.

A block receiver uses an arbitrary function of the observed parities of p pairs. Require every message from every starting block. One class of observations assigned to the same message must therefore meet every product of p three-element subsets of a four-letter alphabet. Equivalently it is a total dominating set in the direct product of p copies of the four-vertex complete graph. This links the problem to [domination in direct products](https://arxiv.org/abs/1908.02445). Every class has that property. A coloring that only works on some starts, an extra channel to communicate the classes, or absolute addresses chosen from hidden data would change the premise.

## An upper bound without guessing a competing code

Let g(p) be a lower bound on the smallest class. Set g(0)=1. In a class of size n, at least one letter occurs at least ceil(n/4) times on the first axis. Forbid this letter. After projection onto the remaining axes the survivors must still meet every allowed product, possibly with repetitions. Thus floor(3n/4) is at least g(p−1). This gives the recurrence

    g(p) = ceil(4 g(p−1) / 3).

We strengthen g(4) from 6 to 7. Suppose six strings suffice for four axes. Forbidding any single letter in any column must leave at least g(3)=4 strings. No letter occurs more than twice in a column. Each column of the six strings therefore contains at least two disjoint matching pairs of equal letters. Every such pair in one column must intersect every such pair in another. Otherwise forbidding their two letters leaves at most two strings, which the two remaining columns can exclude. A pair cannot intersect three disjoint pairs. Each column must therefore have exactly two pairs. Given the two pairs in the first column, both pairs in every other column must use the same four points, joining one point of each first pair. There are only three perfect matchings on four points, and no two columns can use the same matching. Four columns are impossible. Smaller classes were already excluded by the recurrence. The code checks the matching argument independently by enumeration. We use seven as a lower bound only.

At most floor(4^p/g(p)) classes fit in a block. For a fixed number of binary output bits, round this number down to a power of two. This also bounds any binary linear syndrome, regardless of the matrix. We even allow arbitrary nonlinear decoding of the observed parities. For a collection of independent blocks with sizes at most p, use the largest upper rate over all sizes 1 through p, times the available pairs. A downstream decoder may pool all of their output symbols. This is optimistic because it grants fractional bits and perfect packing. We give a second, even more generous bound by declaring every weight pair usable. We compare with data size by integer inequalities, using enclosing powers of two. A ceiling above the payload does not prove a code exists.

## The best small decoders

For one pair parity of one axis carries two labels. For two pairs number each parity symbol 0 through 3. The sum of these numbers modulo five carries five labels. Every class contains at least three cells in different rows and different columns. One forbidden row and one forbidden column cannot hit them all.

For three pairs let a, b and c denote the two-bit outcomes. Read the two two-bit checks a XOR c and b XOR c. Fixing both checks leaves three legal choices for c, with a and b now determined. At most one choice makes a forbidden, and at most one makes b forbidden. The remaining choice works. The class bound gives at most 64/4=16 messages, so four bits are optimal for this block. Each parity flip can be realized by an adjacent physical word in the declared interval. The result holds for every starting block, including endpoints.

[The finite check](blocks.py) generates all single-axis moves, tests all messages against every start, minimizes their move counts and independently checks the minimum sizes by exhaustive search. Translating a parity string by the same XOR at every start and outcome preserves legal moves, so it suffices to search classes containing the zero string.

## Boundary of the result

The ternary rule observes the actual three-valued coordinate and can transmit one ternary digit for each pair. Its rate reaches the three-options-at-a-corner bound before framing. The table implementation ties the complex formula for every possible input. The price established here concerns what the decoder observes. It is independent of whether complex arithmetic is fast. The upper bounds do not exclude long blocks, alternative encodings of the three released arrays, variable-length rates depending on the starting state, or a code that directly observes both full coordinates. A method need not satisfy this local condition to work for ordinary inference.
