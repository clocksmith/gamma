# A sharp bound on directional control with recoverable weights

## Problem

Regard two physical weights as a vector v in a plane or the complex number x + iy. Each state s must be able to choose among four outputs, one for each two-bit command. The final pair of weights must identify both s and that command. The four words in each codebook are distinct bit pairs. Codebooks for different s must be disjoint. Permit signed zeros as separate physical encodings with numerical value zero. The output alphabet is any finite set of bit pairs closed under multiplication by i, with all rotation orbits of size four at the bit level. The signed BF16 square given by an absolute ceiling has this property.

For four outputs V_s let

    d_s = min over unit g of max over v in V_s of g · v.

The direction is chosen first. The compiler may then choose a command. If g is the negative gradient of a linear objective, d_s bounds the achievable projection on that descent direction. It does not bound improvement relative to the unmodified model. In particular it controls neither a hidden state's norm nor which directions are useful in an actual classification task. These are four installed vectors, with no additional bias or intercept read from storage.

**Claim.** List all bit-level quarter-turn orbits in decreasing Euclidean radius, r_1, r_2, ... . Assign the first n orbits to n input states and use their four quarter turns. For every j from one through n, the sum of the j largest directional scores is the greatest possible among *all* injective assignments of four choices to n states. Its value is

    (r_1 + ... + r_j) / sqrt(2).

The competing codebooks can have different lengths within a state and arbitrary nonlinear dependence on both coordinates. They need not use rotations.

## Proof with angular coverage

For any four points of lengths a_1 through a_4, a nonpositive directional score needs no upper bound other than zero. If d is positive, every unit direction must have dot product at least d with some point. A point shorter than d covers no directions. A point of length a ≥ d covers an arc of half-angle arccos(d/a). Let m be the number with a ≥ d. These arcs must cover the unit circle. Thus m is three or four and their half-angles sum to at least π.

The function arccos(d/a) is increasing and concave on a ≥ d. Its derivative for a > d is d / (a sqrt(a² − d²)), which is decreasing. Jensen's inequality gives

    sum of lengths ≥ m d / cos(π/m) ≥ 4 sqrt(2) d.

For three points the coefficient is six. Equality at positive d requires four equal radii and four adjacent arcs of width π/2 without gaps or overlaps of positive length. That is a square centered at zero. Such a set realizes d = a / sqrt(2) exactly.

Now collect any j states. Their 4j outputs are distinct. The sum of their lengths is bounded by the sum over the 4j longest legal bit pairs. These can be taken as j complete quarter-turn orbits. Summing the four-point inequality proves the claim, with equality simultaneously at every j for the assignment above.

Sort any given state probabilities in nonincreasing order. By exchanging two assigned sets, a larger value is always weakly preferable for a more probable state. Express the weighted sum as a nonnegative combination of prefix sums with coefficients p_j − p_(j+1), taking p_(n+1) = 0. The same rotation construction is optimal for every known prior after relabeling. Without that relabeling only the claim about ordered scores follows. If the conditional response is averaged over an input state correlated with a particular gradient, this is still a worst-direction criterion for each state separately.

## A second argument allowing a free choice of center

For a stronger comparator allow the other encoder to shift its reference vector separately on each state when measuring d. This is equivalent to the largest radius of a disk contained in the convex hull. Any such disk has radius at most (sum of the four lengths) / (4 sqrt(2)), even though those lengths are measured from the original origin.

For a convex quadrilateral containing a disk of radius d, move its supporting lines inward to be tangent to the disk. The circumscribing polygon has area at least 4d². In fact the area with m sides is d² times the sum of tangents of the half-gaps between consecutive contact radii. The gaps sum to 2π and are each less than π. Convexity of tangent gives the bound m d² tan(π/m) for m = 3 or 4. The original quadrilateral's area is at most half the product of its diagonal lengths. Their sum is consequently at least 4 sqrt(2) d, and the sum of the four lengths from any origin dominates this sum by the triangle inequality.

If the hull is a triangle, its area is at least 3 sqrt(3) d². Choose a point minimizing the sum L of distances to the three vertices. If it equals a vertex, the area is at most L² / 8 by the product of adjacent sides. Otherwise the sum of the three unit directions vanishes by stationarity, so their angles are 120 degrees. With distances a,b,c, the area is sqrt(3) (ab+bc+ca) / 4 ≤ sqrt(3) L² / 12. Both cases imply L ≥ 6d. The fourth point cannot decrease the sum. A degenerate hull contains no positive-radius disk. This proves the same global optimum even with the free choice of center.

## The strongest magnitude-preserving sign alternative

Allow arbitrary joint preparation of both magnitudes as a function of the state. The four commands can then use any four changes of sign at those fixed addresses. With magnitudes x and y the attainable directions form the rectangle with corners (±x,±y). Its score is min(x,y). Two states cannot use the same ordered magnitude pair. The best j-state sum is the sum of the j largest minima over all ordered pairs. For a legal square with H nonnegative magnitude indices, the j-th largest minimum occurs at

    H − ceil(sqrt(j)).

The independent scalar code for an even state budget b uses b/2 retained bits per magnitude, one command bit per sign, and both top 2^(b/2) magnitude ranges. This achieves the same uniform mean as optimal joint sign preparation. The proof even gives the joint control a free reordering of all pairs when a prior is allowed.

The rotation is exactly a signed coordinate permutation. Computing it by exchanging the two addresses on odd turns and modifying signs realizes the same output and inverse. A mathematical advantage over fixed-address signs is an advantage of the available choices. This argument cannot distinguish which arithmetic implements those choices, show the best distortion under a trained loss, establish the best code on blocks larger than two, or remove the cost of assigning records to states.
