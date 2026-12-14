# Exact capacity with two missing phases

Write A = {0,+,−} for the exponents of 1, ω, ω², with ω a primitive cube root. A command is a class of words in Aⁿ. The receiver sees one word and recovers the class. The encoder knows which physical positions have lost an option. A legal class must contain a usable representative after at most two deletions of one symbol in **distinct** coordinates. Neither side needs to know a distribution. Count a decoder only if it works for every specified restriction. Assume n ≥ 2.

## If any symbol can disappear, the exact maximum is 3ⁿ⁻¹

A command with only two representatives can be erased by forbidding the first one's symbol in coordinate 1 and the second one's symbol in coordinate 2. The same obstruction applies to a singleton. Hence each class needs three words. For a matching construction take all common rotations of (0,x), x ∈ Aⁿ⁻¹. Any two forbidden symbols remove at most two of its three rotations. Return x by cancelling the first phase from the rest. With equality every class has three words, all different in each coordinate, since a repeated symbol lets a single deletion hit two. Such a partition need not be the common rotations. For n ≥ 3 reverse the last phase exactly when the second minus the first is zero. The decision is invariant under the original common rotation and under this involution. The transformed triples still have three different entries in every coordinate, yet their relative orientations depend on the second phase.

A common additive shift to avoid defects is already familiar. See Construction I of [Wachter-Zeh and Yaakobi](https://arxiv.org/abs/1505.03281). Its basic version considers positions barred from using a fixed low level. Here the missing symbol can depend on the position. The arithmetic version over residues is identical to a rotation.

## If one phase always remains, the exact maximum is 3ⁿ⁻¹ + 1

This case matters because either endpoint of a cast interval admits two of the three phases. Two subsets of size two in A intersect. Choose one shared member in each coordinate by a rule known to the reader and relabel it 0. In a seven-word interval the offset residues at the endpoints allow {0,+} and {−,0}. Interiors allow all three. Thus *either* sign can disappear, depending on the original word. A model that lets an endpoint delete 0 as well misses a real degree of freedom. For other widths the shared member might be different. For width two only one pair is ever available. A strip with many such positions cannot simply assume the two-defect hypothesis. Use only blocks certified to satisfy it.

### Converse against arbitrary joint decoders on this observation

For a word w let Z count its zeros, U indicate exactly one nonzero and E indicate the all-zero word. Give it the integer price

    n + Z(w) + U(w) + 2n E(w).

Every legal command costs at least 4n.

* The all-zero word alone costs 4n. At least four words always suffice for this lower bound on price.
* Without the all-zero word a singleton can be erased. Two words must be opposite signs on the same singleton support. Otherwise forbid one nonzero in each of two different coordinates, or their common nonzero. Each singleton support word costs 2n.
* Consider a triple without the all-zero word. In every coordinate with no zero a sign repeats. Forbidding the repeated sign leaves at most one word. That word can have no nonzero in a different coordinate or the second prohibition would erase it. Thus it has singleton support right there. Distinct zero-free coordinates require distinct such words. Consequently the sum of Z+U over the triple is at least n, proving the bound.

The whole alphabet has price n3ⁿ + n3ⁿ⁻¹ + 2n + 2n. Dividing by 4n gives 3ⁿ⁻¹+1. Unused observations or arbitrary nonlinear rules cannot improve this. No probabilistic step or assumed decoding time enters the argument.

### A constructive partition attaining the price

Use the singleton all-zero word and the pair (+,0,...,0), (−,0,...,0). For each nonzero tail x of length m = n−1 create one more command

    (0,x),   (+,f(x)),   (−,g(x)),

where f and g are permutations of the nonzero tails. We require three distinct entries in each tail coordinate, with one exception. When x has singleton support at j, the values at j are x_j, −x_j, −x_j. This is safe. A deletion hitting two members leaves (0,x) with no nonzero outside that same coordinate. All other deletions hit at most one word each. This construction has exactly the desired size and can be inverted by f⁻¹ or g⁻¹ according to the first letter.

Here is an induction proving those permutations exist. For m = 1 take f(x) = g(x) = −x. Given a pair for m, build two unordered outputs for each nonzero (a,x) of length m+1. Let u be the all-plus m-vector and do all operations modulo three.

| Condition | First tail | Second tail |
|---|---|---|
| a = 0, x ≠ 0 | (+,f(x)) | (−,g(x)) |
| a ≠ 0, x = 0 | (−a,u) | (−a,−u) |
| a ≠ 0, x = ±u | (0,−x) | (−a,0) |
| a ≠ 0, x outside {0,±u} | (0,x+u) | (−a,x−u) |

The required column property follows in each row. In the first row the prepended zero preserves the old singleton exception. In the last row the excluded three-element subgroup is closed under adding u. Every nonzero output occurs twice. With leading zero it comes from each choice of nonzero a. With leading sign and zero tail it comes twice from the third row. A sign and a nonzero tail occur once in the first row and once more in the second or fourth row. The bipartite multigraph between inputs and possible outputs has degree two on both sides. Alternate edges on each even cycle, including parallel edges, to split it into two permutations. Swapping the two outputs never changes the column condition.

For n = 2 this gives 4 commands. For n = 3 it gives 10 instead of 9. For n = 4 it gives 28 instead of 27. The additional command becomes a small relative gain as n grows.

### Boundaries

The maximum is for classes reading one of **three** labels at each coordinate. A receiver seeing the full physical word in a seven-value interval is stronger. When two particular positions lose one option each, the volume bound is 4·3ⁿ⁻², obtained by giving the decoder the entire available set. This is greater than 3ⁿ⁻¹+1 for n ≥ 3. Learning the positions, encoding over a larger alphabet and processing across groups can all escape the converse. The shared-member construction concerns a zero-error numerical representation. It gives no conclusion on language behavior and no priority claim about coding theory.
