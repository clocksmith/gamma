# A complex phase and two integer constraints

Use units of the unchanged positive scale of one row. The starting row is q, a vector of integers with length R. Let d be the product of the trained adapter factors in these units, and v = q + d. For now suppose R and L = ||v|| are nonzero.

## Which phase fits?

Take e = q/R as the real axis and the normalized transverse component of d as the imaginary axis. In that plane, v has complex coordinates (R + e·d) + i ||d − e(e·d)||. Among turns of q about the origin, the closest to v uses that number's argument. The result is p = R v / L. This follows from maximizing the inner product with v. In the collinear case take the sign of the real component. At a zero target every direction is equally close.

Every y of length R has squared error

    ||y − v||² = (L − R)² + (L/R) ||y − p||².

For integer y, replacing the squared distance on the right by the sum of the nearest integer errors gives a lower bound even against a code that stores the original row. An equivalent, more convenient certificate holds for **every** positive t. Set k by rounding v/t coordinate by coordinate. Then

    ||y − v||² ≥ ||k − v||² + (t − 1)(||k||² − R²).

Indeed k minimizes the right side over all integer vectors and substituting y gives its left side. Choose t near L/R, or do so separately on every adjacent pair to bound the more restricted comparison. This permits any sign and any permutation within a pair. The unrestricted comparison lets every coordinate interact with every other one. Neither bound assumes that an inverse exists.

## What must survive rounding?

The finite result must have exactly the right squared length and must tell a decoder which q produced it. Rounding p gives neither guarantee. We test two changes.

* Give priority to reversibility for small coordinates. The starting scale s is the largest absolute BF16 entry divided by 16,384. For integer starting magnitude at most T = 512 use simple additive rounding. Above T the possible scaled codes from that BF16 grid spread out. Reserve this space for the length correction. Define g(q) componentwise to be zero up to T, sign(q) times 2(|q| − T) between T and 2T, and q thereafter. Round the increment d independently in the small coordinates, forming v' with those entries fixed. The remaining entries of v' equal v. Solve ||v' + a g(q)||² = R² for the root near zero and round. This changes the quantizer, so the fitted integer point need not stay in the ideal plane. It is generally a different rotation. Compare explicitly with directly rounding p.
* A unit move ε on component j changes squared length by 1 + 2 ε yⱼ. Use different large coordinates, choose steps toward the missing energy while favoring small increases in distance from p, and solve a final integer sum by matched pairs of such changes. Reject a failed construction. Use the same repair algorithm on the direct rounding control. No proposed change becomes visible until the complete preflight succeeds.

## Recovering the angle from the live row

In the absence of rounding error, w = y − d in a large coordinate satisfies w = q + a g(q). The ideal inverse against trial c uses sign(w) times

    (|w| + 2Tc)/(1 + 2c)   for |w| ≤ 2T(1+c)
    |w|/(1+c)              otherwise.

Keep the small components y − round(d) exactly when their recovered magnitude is at most T. For the others solve for the trial that returns the **observed** sum of squares of y, and snap the estimates to the nearest admissible code of the BF16-derived grid. This is a candidate inverse, not a proof from approximate arithmetic. A preflight runs this same decoder on the proposed row and compares all 3,072 words to q. Reject unequal length, any different word, invalid data or overflow. At commit, recompute from unchanged inputs and check the digest against the prospective destination. The inverse operates on the installed row only, with the same factor product and scale. Its expected digest is used only to check the output.

For fixed parameters let F and D be the deterministic finite implementations. On the accepted domain D(F(q)) = q by the explicit preflight. If F(q) = F(r) for two accepted inputs then applying D gives q = r. That is injectivity on a checked domain. It gives no guarantee of acceptance. The acceptance rate and the achieved error are the experiment. It does not rely on perfect floating inversion, an equality of a real transform to a discrete rotation, SHA-256 being mathematically injective or recovery of discarded BF16 information.

To replace one active set by another, decode one row of the old aggregate and fit the target aggregate from that row. Retaining both sets of immutable adapter factors during the transition is charged. No previously edited row is assumed to lie on the original BF16-derived alphabet.
