# What a quarter turn can store

Take a fixed row of n initial weights q and known displacements d. Let Fᵢ(v) be the ordinary binary16 sum of v and dᵢ, evaluated as specified in [the plan](PLAN.md). Let yᵢ = Fᵢ(qᵢ). Put the admissible source alphabet in numeric order with −0 immediately before +0. Fᵢ is nondecreasing. Its inverse set at any finite yᵢ is an interval, possibly a singleton. Both sign bits of zero are significant. All results below concern finite valid input rows.

For a fixed **ordinary** output row y, let mᵢ denote the size of this inverse set. The K = ∏mᵢ possible inputs have a mixed-radix rank in [0,K). Use the order of input columns, with the first digit least significant. An ordinary sum and the known factors alone cannot distinguish any two inputs in this class. A fixed-length external index sufficient and necessary for every member of this class costs ⌈log₂ K⌉ bits. Selection on actual data, variable lengths, restricting the source alphabet, and using outside information change the lower bound.

## An invariant position list

A bin is the pair of words with the same first 15 bits. Use raw bit order for the two positions within a bin, including when numerically negative. For each column, the bin and dᵢ determine the set of possible sources of either word. If there is exactly one possible source, its ordinary output and original weight can both be recomputed from either observation. Call the index free. Thus the free list, including the original assignment of low bits, is available after *any* change confined to those positions and those low bits. Other columns are left exactly ordinary, which makes their multiplicities known too.

Encoding chooses an injective description of the row rank in the free cells. On undo reconstruct the free list, read the encoded rank, reconstruct the ordinary outputs, expand the rank into digits and pick that ordinal in each inverse interval. This restores every input separately. Rows from distinct ordinary outputs cannot decode to the same string because the string determines that output. A malformed rank is rejected. Check capacity before any update. Restrict the domain to classes where all ranks fit. One difficult row can reject the entire matrix.

## The actual rotation

Write a,b for two distinct binary16 values with a common 15-bit prefix. Pair one cell containing a and one containing b. Set z = a + ib. The exact complex rotation

    z′ = (b+ib) + i (z − (b+ib)) = b + ia

has a quarter-turn inverse about the same center. Execute it by selecting the exact two words. There is no numerical trigonometry. Each pair uses a center at a corner of its bin. This changes exactly two low bits. The operation as used here is exactly equivalent to a swap. It preserves even the signed-zero histogram. On decode there is no requirement to remember a sequence of pairings. Canonically match the selected columns of each kind in increasing order.

## Exact conditional cost

Within bin b let lᵦ,hᵦ be the counts of free cells assigned the two values in y. The number of distinct assignments changing exactly 2t cells is

    Nᵦ(t) = binom(lᵦ,t) binom(hᵦ,t).

Choose the departing cells from both sides. Their pairing cannot affect the output. Every legal histogram-preserving change of free cells is reached this way. The coefficient of Xᵗ in

    P(X) = ∏ᵦ Σⱼ Nᵦ(j) Xʲ

therefore counts the assignments requiring t exchanges. For K possible sources, let T be the smallest integer with the sum of coefficients through T at least K. Some source requires at least T exchanges by counting. Selecting the first K outputs by increasing t attains this bound for every ordinary row. For equiprobable sources this ordering also minimizes expected modified words. No equiprobability assumption enters the worst-case statement or the empirical tables.

Bin order is by unsigned magnitude bits, then by sign. At fixed total t, read the bin counts from highest to lowest bin with smaller counts ordered first. Within a choice of j in the current bin, the remaining lower-bin assignments vary fastest, then the low-position choice, then the high-position choice. Subsets of fixed cardinality use colexicographic rank (sum of binomials of the zero-based indices with denominators 1 through j). This specifies an inverse without saving any index list. Disjoint controls instead pair the first low with the first high, the second with the second, and so on within each bin. They offer at most Σ min(lᵦ,hᵦ) binary choices. A fixed number of exchanges admits the corresponding binomial coefficient of assignments. For the unrestricted binary control any free coordinate can be toggled, with no histogram constraint.

Recompute T with **all** positions including ambiguous ones. An algorithm still keeping all high bits and the per-row histogram cannot beat this possibly smaller count for a whole class. It could face conflicts between classes. Whenever the two T values coincide our worst-case number is optimal even in the larger class. This says nothing about recovery with a stored index, moves across rows, a different high-bit policy, total squared error, runtime or decision accuracy.
