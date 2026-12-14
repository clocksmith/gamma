# Why integer prices can limit even a better decoder

Consider a single shape of four coordinates. Each has width two or three. A move may change a coordinate by at most one. A legal label class C contains the destinations for one particular requested label. From each starting corner exactly sixteen destinations are reachable and all sixteen labels must be available. Thus every class must hit each corner neighborhood exactly once. This is sufficient as every other start has a neighborhood containing a corner neighborhood. The [class enumeration](../phase_four/PROOF.md) enumerates all such classes. Assigning each destination to exactly one class then gives a complete decoder. Counting coverage at any corner shows that exactly sixteen classes were selected.

Let n(s) count starting points of type s from a **fixed** physical allocation. The cost of class C is the integer

    w(C) = sum_s n(s) min{changed coordinates from s to v for reachable v in C}.

The total of these costs, divided by sixteen, is the expected number of changes for a uniform requested digit. It is also the average over the sixteen common digit shifts of any prescribed message. Independence of physical cells is unnecessary. Neither the best shift for a particular message nor the unshifted cost is bounded by this average.

Assign an integer price p(v) to each destination. Require for every legitimate class

    sum_{v in C} p(v) ≤ 1,000,000 w(C).

Summing over any partition pays for each destination exactly once. Divide by one million and round the lower bound **up** to an integer. Prices may have either sign. The optimizer uses dual multipliers from a continuous relaxation, rounds each toward negative infinity, and subtracts the largest remaining excess from each price. Since every class contains at least one point, this repairs every violation. The independent checker never needs the floating optimization result. It verifies every inequality on the entire class list. All sums for one class have at most 16 prices, each bounded in absolute value by 10¹⁷. The products of a cost and the denominator are at most 8·10¹⁴. The total over destinations uses arbitrary precision integers.

A second bound subtracts the minimum frequency from every start. The removed, uniform part costs at least the [uniform optimum](../phase_four/README.md) multiplied by this minimum. For each remaining start alone, sixteen labels must use at least sixteen different reachable destinations. Even assigning them to the sixteen closest choices cannot cost less than the sum of those distances. Add both terms. Take the larger of this bound and the price bound separately by shape, then sum the results.

## Matching upper bounds

A feasible partition defines a four-bit table even if its discovery used a time-limited integer solver. Encode its label as two exponents, each modulo four. Given the four positions a,b,c,d, the ordinary turns would have labels a+2b and c+2d modulo four. Store the two additional exponents which move this pair to the wanted phases. Two four-bit entries share a byte. The three table lengths 36, 54 and 81 therefore need 18, 27 and 41 bytes. An ordinary table lookup implements the very same maps.

The checker decodes the two phase choices with exact powers of i. For each possible starting point and requested label it finds the cheapest reachable representative, rejecting an absent label. This computes the cost of the actual decoder. A matching lower bound proves optimality regardless of solver status. An unmatched upper bound remains achievable. A gap leaves an interval. The comparisons use sixteen times the average movement and keep every value integral until rendering the tables.

A different table can be learned for each shape and each of the fifteen distributions in the comparison against an unrestricted fit. This gives 1,290 bytes altogether. The separate test transferring A alone uses just 86 bytes. Locations, interval assignments and orientation come from the earlier study. The proof is local to these choices and an individual four-coordinate decoder with uniform command shifts. A different allocation, a longer code or an extra observation can evade the bound.
