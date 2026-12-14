# Giving the scalar controller both coordinates

Each pair consists of two independently mutable low parities under this relaxation. The original cell rules give both choices on each axis even at a boundary. With twelve observable bits and eight output bits any linear decoder of full capacity has a four-dimensional kernel. Affine offsets relabel the cosets. Permuting all twelve bits is now free in the abstract movement comparison.

Take any four independent columns of a generator for the kernel and reduce to identity. The remaining eight columns, up to order, form a multiset with repetitions from sixteen possible binary columns. Thus it suffices to check the 490,314 multisets, including zero and repeated columns. Write the eight-bit rows of the remaining matrix as r0 through r3. Decode by taking the last eight bits and XORing ri for each corresponding one among the first four. For a uniform target label and fixed starting word every required syndrome has the same probability. For each of the 256 syndromes z the minimum cost is

    min over h in [0,16) of popcount(h) + popcount(z XOR (h0 r0 XOR ... XOR h3 r3)).

Enumerate in lexicographic order of the sorted eight columns, choosing the first minimum of the total cost. The native solver applies the binary minimum recurrence for each row. A second checker directly evaluates all sixteen choices after sorting by the symmetry of the four rows. It must find the same global minimum and score the selected representative anew. Report this comparison even if it beats every one-change arm. It targets average minimum movement and gives no guarantee of minimizing physical error on a specified weight tensor.
