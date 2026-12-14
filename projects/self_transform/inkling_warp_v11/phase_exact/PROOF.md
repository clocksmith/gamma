# Exhausting the allowed angles without a floating-point angle test

## Finite program

Let M = 16,384. The starting pair z and desired pair w are Gaussian integers. Each coordinate of z has magnitude at most M. For any integer j from −M to M put u = j/M. The second coefficient is v = round(2jM²/(M²+j²))/M. The program applies the following three assignments with nearest-integer rounding, breaking halves away from zero.

    x ← x − round(uy)
    y ← y + round(vx)
    x ← x − round(uy)

Reject an intermediate outside the signed 16-bit range. The negative instruction inverts the accepted path, since rounding is odd and each addition uses the other, unchanged member of its pair. For the broader family, take any two exact quarter turns before and after this program. On undo reverse their order and signs. The rotation proposal here has one free parameter. The right angles have no intermediate rounding. No translation is allowed. We grant even an independently chosen parameter and two right angles at every pair.

## Necessary interval

Let x now denote the real coordinate pair before a given lift and y its desired output. When a right angle follows the lift, rotate the target by its inverse in a wider integer format. This changes no squared distances. First test identity for the original target. Thereafter a better integer output than error E must have squared error at most E−1. Stop if E = 0. The [three-shear perturbation bound](../radius/BOUND.md) gives a distance of at most 25/8 between each allowed integer result and the ideal rotation

    R(u)x = (1+iu)x / (1−iu).

Consequently a necessary condition for an improvement is

    |R(u)x−y|² ≤ (√(E−1) + 25/8)²
               ≤ E−1 + ceil(25 ceil(√(E−1))/4) + 10 = B.

Compute the integer root by checking integer squares on both sides of the proposed ceiling. Put D=|x−y|², F=|x+y|² and H=(x−y)·i(x+y)=2(x₂y₁−x₁y₂). Multiplication by |1−iu|² and then M² gives the exact integer condition

    (F−B)j² + 2MHj + M²(D−B) ≤ 0.

When F−B is positive the minimum integer lies at a clipped neighboring integer of −MH/(F−B). We check the quotient truncated toward zero and each available neighbor. If even this value is positive, no improvement is possible. Otherwise a binary search on each monotone side locates the extreme admissible indices. We visit the entire interval, stopping early only on an exact hit. The bound computed at entry may stay in force as E decreases. For a flat or concave polynomial positive at both endpoints, skip the whole range. In every other flat or concave case visit the full range. The search uses no trigonometric estimates or learned pruning rule.

For x=0 no turn changes x. For all other inputs take all four possible final quarter turns. Negating the initial quarter turn's result and the rotated target simultaneously leaves the error unchanged by odd symmetry, provided intermediate signs are admissible both ways. The first intermediate has magnitude at most |x₁|+|x₂|. The second and third are coordinates of the final pair, whose length is at most √2 M + 25/8. Thus only a start whose two magnitudes both equal M requires all four initial quarter turns. The search visits them in that case. The unchecked orientations are also included in a separate exhaustive sample.

## Ranges and verification

A target coordinate after rotation has magnitude at most 32,768. D and F are at most 2·49,152². The absolute value of H is at most 2³¹. B is below 4.84 billion. For |j| ≤ M, even the sum of absolute values of the three polynomial terms is below 3.8·10¹⁸, within signed int64. All shift products before rounding have magnitude at most 2²⁹. A row contains 1,536 pairs. Integer row sums fit int64. The global sum after weighting by squared FP32 row scales uses unbounded integers and a common power-of-two denominator.

Errors add because each pair's choices are independent and the row scales are fixed, positive and shared by both coordinates of every pair. The best assignment attains the summed minimum. Its angle map costs 7,077,888 bytes before a 32-byte header and 32-byte checksum. The wider alternative also spends 1,769,472 bytes on quarter-turn nibbles. Even if they attained smaller errors, these maps would be far larger than 21,760 bytes. The solver is an oracle for what the function can express, not a compact packet compressor.
