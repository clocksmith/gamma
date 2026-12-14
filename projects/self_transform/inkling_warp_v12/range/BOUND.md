# How much can a tiny coordinate move?

An FP32 buffer can carry one fractional bit after a 2⁻²³ center almost up to magnitude one. Three fractional bits reach 1/4 and seven reach 1/64. The freedom to reassign small BF16 inputs is essential. The construction trades an increased displacement of tiny starting coordinates for the wider range. It does not assert that every BF16 input is originally a multiple of a small power-of-two step.

## Coordinates

Let G = 2²³ and P = 2ᵇ. Use the [same representation](../residues/PROOF.md) with b in {1, 3, 7}. In a word with center n and remainder r the fine integer is k = Pn + r, with −P/2 ≤ r < P/2. Require |n| < 2²⁴ and either r = 0 or |k| < 2²⁴. Its rendered value before the exceptional swaps is k/(PG). Both branches are exactly representable, including the negative half tie where the center is recovered as floor((k+P/2)/P). Negative zero has its own exceptional code. The input signs never have to be inferred from a rounded value. The carry has **b binary digits per center**. No extra storage word is used. Only the signed center enters a shear function.

The threshold BF16 exponent for exact fine ticks is 111−b in biased form. Below this exponent all positive values are below 128 fine ticks, and exactly 127 of those positive values are already integers in fine units. Thus there are M = (110−b)·128 positive exceptions. Assign their reversely ordered magnitudes to spare ticks of the same sign, reserving the first negative slot for negative zero. At fine magnitudes [2ᵖ, 2ᵖ⁺¹) for p ≥ 8, BF16 and coarse grid addresses each consist of multiples of a power of two. Their union is the multiples of min(2ᵖ⁻⁷,P). Skip this union. Otherwise a spare could collide with an ordinary value. Even for b = 1 at least 16,256 positive slots exist below 32,768 fine ticks. That exceeds M+1 = 13,953.

As before, swap the FP32 word of each exception with its assigned code at the interface. Reject the displaced spare spelling. This keeps the representation injective. The [algorithm](range.c) uses integer rank and inverse-rank arithmetic. The reference [enumerates](cells_range.py) the finite sets and checks all 65,536 BF16 words. It computes the initial magnitude of n for every nonzero carry. The largest for b = 1 is 14,080. The largest for b = 3 or 7 is smaller. In all three cases |n|/G < 1/512 for each initial nonzero carry. This also follows by construction, since its fine magnitude is below 32,768 and centered division rounds to the nearest coarse center. The one-bit list ends at 28,161, safely short of the possible half tie at the upper bound.

## Three-step bound

**Claim.** Start from BF16 values of magnitude at most 19/32, expanded exactly into FP32. The bound includes all three measured projections. For a fixed representation with b = 1, any sequence of at most three of the bounded paired operations below is admissible, including the direct two-step remainder after peeling a program. For b = 3 the same proof covers one operation. These are sufficient limits.

The original question concerned one tiny source next to an observed maximum, with its partner fixed and the Cayley rotation. The extension here also covers the independent real shears and changing partners between programs. This extension follows from the coordinate bounds below. The stress data address the specified fixed partners. No claim that all possible stacks were enumerated is needed.

Let X be an upper bound on all |n|/G and Y one on the same quantity for just the nonzero-carry members. The triangular rotation in real arithmetic before integer rounding has matrix

    [ 1−bc   −(a+c−abc) ]
    [   b        1−ab   ]

where the first and last shears subtract a and c times the other coordinate, and the middle shear adds b times the first. Here a, b, c denote shear coefficients only. In a phase instruction a=c, |a|≤1/8 and b is the fixed-point approximation to 2a/(1+a²). The [independent audit](audit_range.py) checks every legal magnitude. The diagonal entries have absolute value at most 1, and the two off-diagonal entries at most 1/4. For three independent real shears, each coefficient has magnitude at most 1/8. Use the weaker bounds D = 65/64 and C = 129/512, respectively, for **both** families. They cover shifts and waves without a turn too.

Each of the three rounds introduces at most half a center unit. Propagating each disturbance through the remaining exact linear shears gives an infinity-norm bound

    ((1 + 1/8)(1 + 1/4) + (1 + 1/8) + 1) / 2 < 2.

Each later addition to a coordinate is bounded even if an earlier operation changes a wave index. Its single possible wave contributes at most 128 × 256 center units. The final shift contributes at most 127 × 32 × 128. The sum including rounding is bounded by H = 552,962/G. The row magnitude limit of 127 matters. This is a bound for the validated program language.

The remainder travels with its original coordinate. Without knowing the next partner, use

    X' = (D + C)X + H
    Y' = DY + CX + H

from X₀ = 19/32 and Y₀ = 1/512. The largest unmodified inputs are coarse. Unpaired coordinates only retain their previous bounds. At each step X' < 2, and the fractional guard uses Y' + 1/(2G) to include the half tick.

| Programs applied | X, rounded upward | Y, rounded upward |
|---:|---:|---:|
| 1 | 0.818543 | 0.217500 |
| 2 | 1.103486 | 0.493051 |
| 3 | 1.464672 | 0.844699 |

Consequently the guard accepts the entire chain at one bit. The normal branch has the strict cap 2 even when X passes 1. With three bits the first bound 0.217500 is below 1/4. The independent code checks the inequalities as exact rational comparisons.

Each accepted inverse reverses the integer additions in order, conditioning on an unchanged partner at each addition. Undoing C, B and A returns to the starting state. Reapplying B and C then follows a shorter direct chain satisfying the same bound. No magnitude estimate for five **forward** programs follows. This argument requires the same fixed representation throughout, disjoint pairs within one step, at most one wave per coordinate, the declared coefficient limits, and exclusive writes at the program boundaries. Near ±2, or with a longer stack, preflight remains necessary. The bound says nothing about the fidelity of the resulting weight change or the quality of an answer.

## Derivation check

Write R(t) for the upper shear with off-diagonal −t and L(t) for the lower one with off-diagonal t. Acting on a column vector the order is R(c)L(b)R(a). Hence the last upper shear sets the top-left term to 1−bc, while the preceding lower shear has already set the bottom-right term to 1−ab. An earlier display interchanged these diagonal terms. The symmetrical bound on both magnitudes, the code, the execution order and the measured results are unchanged. The [rational product check](product.py) verifies unequal turns as well as equal ones on an illustrative finite set. The uniform inequalities above use the coefficient bounds, not that sample.

The original pre-run [carry lock](https://github.com/clocksmith/gamma/blob/bdecdcea95105ea83b833160cf71786a06445a84/projects/self_transform/inkling_warp_v12/carry/LOCK.sha256) and [band lock](https://github.com/clocksmith/gamma/blob/4a9080fe9b94bf2882fccd859ed262bd45a67122/projects/self_transform/inkling_warp_v12/bands/LOCK.sha256) also identified this prose file. Their current digests follow this correction. The numerical inputs, runtime programs, scoring functions, original matrices and control results have not changed.
