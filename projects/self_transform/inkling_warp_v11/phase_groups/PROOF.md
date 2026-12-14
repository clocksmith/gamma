# Why every order-sixteen group occurs

The fixed resource question asks about multiplying four independently chosen elements of a finite group of order sixteen in an arbitrary fixed order. A position may use **any** function of its own coordinate. The last operation can permute all labels. For the power subcase it takes the coordinate as an exponent. Larger groups followed by noninjective decoding, extra conditional branches and multiple codes selected per symbol are outside this question. The joint decoder of the [four-weight proof](../phase_four/PROOF.md) has none of these product restrictions.

## Reading the multiplication tables

Every nontrivial group of order a power of two has a normal subgroup of index two. For completeness, conjugacy classes outside the center have even size by orbit-stabilizer. Hence the center has even order. Pairing each element with its inverse shows the center contains a nonidentity involution. Its subgroup is normal. For order two use the trivial subgroup. At larger orders take the inverse image of a subgroup of index two in the quotient by this involution, by induction. An index-two subgroup is normal since the complement is the remaining left and right coset.

Let H be such a subgroup, and pick t outside it. Write representatives as x t^i with x in H and i either zero or one. Conjugation by t on H gives an automorphism a. With b = t² in H we have

    a(b) = b
    a(a(x)) b = b x.

The law is therefore

    (x,i)(y,j) = (x a^i(y) b^(ij), i XOR j).

Starting at the identity, [index_two.py](index_two.py) enumerates all permutations fixing identity on H, retaining exactly the automorphisms. For each one it considers every b satisfying both constraints. The formula contains every possibility by the preceding argument. Even without relying on the converse theorem about extensions, each retained table is directly checked for associativity, identity and bijective rows.

## When two tables are the same group

An isomorphism preserves order, centralizer size and square-root count. Start by identifying identity with identity. From a partial assignment, choose an unassigned element and try every unused image with the same triple. Close under products in both orders, aborting only on conflicts or a mismatched triple. A complete consistent assignment is a bijection preserving every product. If no assignment extends the current one, that branch has no isomorphism. In particular it is sound to reject an alleged new type only when the checked map is present.

The enumeration stores a source subgroup, automorphism, coset square, target type and explicit isomorphism from every extension. One representative of each class is retained. The first six final representatives come from the earlier study. Every type must be reached from some extension even if preloaded. For the other groups only relabeling matters. The independent [known count](https://kconrad.math.uconn.edu/blurbs/grouptheory/group16.pdf) is an additional check.

## The comparison

Identify the central index in a ternary coordinate, or the first index in a binary one, with identity. Move all fixed reference factors to the right using conjugation. This operation changes neither the independence of the coordinate functions nor the mutual-inverse constraint on normalized endpoints in the power setting. A fixed right factor relabels the output. With sixteen shifts every position is charged once for every label. Cost depends only on the partition into equal labels.

A corner has sixteen reachable points. Their products have to be distinct. If two partial products coincide, appending any identical continuation gives a collision. At each stage the partial product search therefore retains precisely the assignments that distinguish each partial corner. After four coordinates this implies validity at every interior point too, because each interior point can reach all destinations of some corner. Ascending and descending physical indices of a ternary position cost the same on the two symmetric input laws. We evaluate one orientation in that computation, accounting for multiplicity when distinct.

A second search takes a fixed corner and transports the entire multiplication table into the labels 0 through 15 assigned by subsets of the four first generators. Every other endpoint is chosen in this same naming, subject to a permutation at every mixed corner. Grouping identical transported laws never changes feasibility or cost. Their counts weight the full search. Both implementations must agree on the number of assignments, the minima over each width arrangement, the optimum for both distributions, and the scores of the first program's specific attaining products. Both are written inside this project.

## Physical scores

For a valid table, record the sum over all sixteen labels of the least number of changes required at each possible starting point. Keep all distinct price vectors before and after endpoint reflection and permutations among equal widths. Prefix permutations place all binary and ternary patterns in the ordered product. Equal vectors are interchangeable on every possible histogram. For each retained vector we store one attainment table and reproduce every entry from its destination choices. Price vectors can distinguish decoders that tie on average over either symmetric law.

On any observed shape histogram the minimum dot product over this set, divided by sixteen, is the exact optimum with a single group decoder chosen for that shape and active state. Taking the minimum price at each point and then the dot product yields a lower bound, allowing the decoder to change with the starting point. A per-point competitor is not generally implementable without sending extra information to the receiver. A failure against this oracle is compatible with beating every fixed decoder.
