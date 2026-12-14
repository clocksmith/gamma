# The missing degree of freedom

Consider a row with a positive grid step s. Divide by s while working on that row. Let z be one adjacent pair of starting integer codes viewed as a complex number. Let w be the same pair after the complete adapter's direct merge. Write a = |z| and b = |w|. Weight error here means distance to w, divided at the end by the norm of the target change. The experiment does not normalize by the generally much larger starting weights.

## Even a different phase at every pair

For any phase, |w − exp(iθ)z| is at least |b−a| by the reverse triangle inequality. Phase alignment attains this bound, including the degenerate case when either length vanishes. Independent phases therefore give exactly the sum of these squared differences in grid units. An arbitrarily complicated nonlinear dependence of the angle on the current state cannot repair a change of radius while preserving that radius. Any number of exact rotations of the **same** pairs has this limitation. Different pairings between steps invalidate the argument.

For a single integer rotation let u be the effective half-angle tangent with |u| ≤ 1 and v = 2u/(1+u²). Use x ← x − round(uy), y ← y + round(vx), x ← x − round(uy). Each update is a shear with an exact integer inverse for all accepted intermediates. Without rounding, the three shears multiply by a unit complex number. The first rounding residual propagates along (1−uv, v), which has norm one. The second propagates along (−u,1) of norm at most √2. The third has unit gain. Each residual is at most half a code. Consequently the distance from the exact rotation is at most 1 + √2/2 < 7/4. If v is rounded to Q14, use the exact effective u when defining the ideal rotation. The middle product has an additional absolute error of at most one code since the intermediate x fits signed int16. Now the distance is at most 1 + 3√2/2 < 25/8. This assumes exact products or wide accumulators and nearest rounding. It allows any independent angle in this range. An exact multiple of a right angle can also be applied by signs and permutation where the results fit.

The corresponding radius drift is at most the same bound. For k steps add the k bounds, even if the selected angles change after every step. Subtract the allowance from each absolute radius discrepancy before taking the positive part and squaring. These conservative results are **lower** bounds. They need not be attainable. Their scope excludes an independent translation, asymmetric shears, changed pairings, overflow, clipping and other mechanisms that can alter radii.

## A separate gain for each row and head

Grant each group of 64 pairs a real g ≥ 0. Even with freely chosen phases the squared error within the group is at least the minimum of Σ (b−ga)². With δ = b−a the minimum equals

    Σ δ² − (Σ aδ)² / Σ a².

When all a vanish, omit the quotient. Otherwise g = Σ ab / Σ a² is feasible. A final nearest rounding can reduce the error norm by at most √32 in each group of 128 real coordinates. This gain model is a separate alternative, without intermediate rounding. It does not bound arbitrary functions of radius.

## Checking the arithmetic

The buffers q and p after the direct reference merge are the numerical inputs to the theorem. The direct product itself uses the original FP64 procedure. Put C = 1024. For each pair compute r = floor(Ca), t = floor(Cb), checking both integer square inequalities with signed 64-bit operations. For z = t−r the squared discrepancy in units of 1/C lies between max(0,|z|−1)² and (|z|+1)². For the gain model,

    |Σ (Ca)(Cδ)| ≤ |Σ rz| + Σ (r + |z| + 1).

This follows by expanding Ca = r + e, Cδ = z + f with 0 ≤ e < 1 and |f| < 1. Subtract the integer ceiling of the squared upper bound divided by Σ (Ca)² from the discrepancy lower bound. Clamp this lower bound to zero. Use the integer floor of its square root before subtracting the rounded-up final allowance. An upper witness is g = 1.

The largest squared pair norm is 2³¹. Its scaled square is at most 2⁵¹. Even 1,536 terms of (√(2⁵¹)+1)² fit int64. The gain calculation squares a group sum only after conversion to an unbounded integer. The final weighting converts each binary row scale to a common power-of-two denominator, then sums squared lengths with unbounded integers. The direct and fitted changes use the same scale in every comparison. No eigensolver, trigonometric approximation or floating-point tolerance can choose the winner of the integer test.
