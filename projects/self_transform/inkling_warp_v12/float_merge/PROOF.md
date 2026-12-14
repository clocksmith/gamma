# A local inverse for merging into the expanded checkpoint

Consider a finite BF16 source word of magnitude at most one, including either zero, expanded without change to single precision. Write its value as x. The displacement d is a known FP32 number of magnitude at most one. Every operation uses round to nearest, ties to even with gradual underflow. Equality of words distinguishes the two zeros. Write R for FP32 rounding and B for rounding an FP32 number to the nearest BF16 word followed by exact expansion.

**Goal.** Keep the conventional merged word whenever subtracting and rounding to BF16 can already recover the source. Give every other input its own nearby FP32 word. The inverse gets only the merged word and d. The domain restriction matters. This does not restore arbitrary FP32 weights rounded into BF16.

At either signed zero displacement the operation and its inverse are the identity. Otherwise define

    P(x) = R(x + d)
    Q(y) = B(R(y − d))
    E = max(−64, floor(log2(|d|)))
    h = 2^(E−22)
    a = nearest_integer(d/h) × h
    T = 512 h

Take the nearest integer for a with ties to even. These scales are exact. The bias in a is at most h/2. One may use an exponent field instead of a logarithm. If Q(P(x)) has the original bits, return P(x).

### When can this fail?

If |x| ≥ T, then |d|/|x| < 2^14. For a rounded sum and subtraction in FP32, put u = 2^−24 and t = 2^−150. The absolute error from the first operation is at most u(|x|+|d|)+t. The second adds at most u times the magnitude of the unrounded difference plus t. The resulting error divided by |x| is at most

    (1+u) u (1+2^14) + u + (2+u) t / T < 2^−9.

Here T is at least 2^−77. The distance from any such x to its nearest distinct BF16 neighbor is at least |x|/256, including at bin boundaries. Thus the rounded difference returns the original word. All failures have |x| < T, with zero included.

### A set of unused destinations

Let b(x) be the 15-bit unsigned magnitude of the original BF16 code. For an input that fails the return test set

    j = b(T) − 1 − b(x)
    k = 514 + 4 j
    F(x) = a + signbit_direction(x) × k h

The sign direction is +1 for positive values and positive zero, −1 for the others. The largest b(T) is 14,592. Thus 0 ≤ j < 14,592, k < 65,536, and |a/h| ≤ 2^23. Every coefficient and final result is exactly representable as an integer times h in FP32. Distinct inputs to this branch have distinct offsets from a. Larger exceptional magnitudes get smaller offsets. This construction can be numerically poor close to zero. It is an injection with a measurable distortion, with no optimality assertion.

Suppose this were a conventional rounded destination R(z+d) for any permitted source z. At the candidate destination the FP32 spacing on either side is at most h, since its magnitude is less than 2^24 h. Hence |z+d−F(x)| ≤ h/2. Combining this with |d−a| ≤ h/2 gives

    |z/h − signbit_direction(x) × k| ≤ 1.

In particular |z| ≥ 513 h. A BF16 number of this magnitude is a multiple of 4h. Both k and −k have remainder 2 modulo 4. The distance is at least 2, a contradiction. No reserved word is the conventional sum for **any** source. No table of learned exceptions is needed.

### Inverse and changes of active set

On the ordinary branch return Q(y) only if the candidate belongs to the admitted alphabet and reproduces y on addition. Otherwise, subtract a, read the sign and integer offset in units of h, and invert the two affine formulas. Reject any noninteger or out-of-range code, inconsistent sign, ordinary candidate encoded as an exception or failure to re-encode to the exact input word. Check d, the input domain, floating-point mode and buffer ownership before a live change. The numerical result alone cannot identify the right d or detect every corrupted input. Require separate packet and destination hashes.

For a known active set S compute its aggregate d in fixed adapter order at each address. The canonical transition to set U is the inverse for S followed by the encoder for U on the same live address. Both changes fit in scratch registers. This gives a bijection between the two finite image sets. By cancellation, removing a program while keeping others yields the same word as direct installation of the remaining set. The argument requires the original factors and a fixed reduction convention. It does not imply that ordinary floating-point sums are associative. It is also different from integer translation with a single subtraction at removal.

The two sources +0 and −0 collide on any ordinary nonzero displacement far from underflow. Consequently there can be no exact inverse for the unmodified sum on the entire stated alphabet using just d and y. The reserved words trade exact reproduction of a few sums for an unconditional inverse on that domain. A particular observed collection could have no such problem, which is why we measure ordinary subtraction and nearest-source recovery first.
