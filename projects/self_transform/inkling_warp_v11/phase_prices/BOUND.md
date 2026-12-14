# What no four-weight method can evade

Consider permitting both axes to move in the [four-coordinate problem](../phase_four/PLAN.md). At a corner, the total movement over all 16 symbols **equals 32**, for every admissible decoder. There are only sixteen destinations, all must carry different labels, and each coordinate differs at eight of them. This gives an exact check on every shape.

Suppose a starting point has m middle positions among the ternary axes. The other 4−m positions each have two choices, the same and one neighbor. Each middle position has two neighbors. The number of destinations at distance r is the coefficient of x^r in

    (1+x)^(4−m) (1+2x)^m.

Every label requires a different destination. Sum the sixteen least distances to obtain the following lower bounds, even under free selection of the decoder for that start.

| Middle coordinates | Total movement at least | Mean per symbol at least |
|---:|---:|---:|
| 0 | 32 | 2 |
| 1 | 26 | 1.625 |
| 2 | 24 | 1.5 |
| 3 | 23 | 1.4375 |
| 4 | 22 | 1.375 |

A corner does not reveal the benefit of a phase code. Only middle positions can produce one. A decoder that realizes a row of this lower envelope need not realize any other row. Testing whether any one procedure achieves all these per-start opportunities is stronger than optimizing at a prescribed average distribution.

## Why knowing the starting point changes the bound

Free endpoint functions into a fixed group are closed under permutations of the coordinates when every ordering is available. They are also closed under reflecting either axis. For a particular nonmiddle coordinate only two values can occur among that start's candidate destinations. Restrict a ternary decoder to the chosen two positions and relabel them as a binary coordinate. Its ability to recover the symbol for every remaining start survives. Conversely, extend a binary coordinate into a ternary axis with the center taking one binary value and **both** extremes the other. Every corner still sees both binary values and any new middle start sees those as well. The one-step distances at the original nonmiddle start agree. Both constructions preserve the arbitrary-coordinate-functions property and also hold for unrestricted decoders.

It follows that with this free choice only m matters, even across different counts of ternary positions. This statement is false in general for one fixed decoder. We compare the fixed table's highest and lowest cost at each m with the stronger bound. Taking pointwise minima gives the competitor a free decoder selector. This does not assert that one code can attain these minima for an unknown stream.
