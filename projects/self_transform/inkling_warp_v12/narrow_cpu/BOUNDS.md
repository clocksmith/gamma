# Which columns need exact preimage search?

The [scalar code](../narrow_merge/PROOF.md) uses the whole alphabet at any column. The proposed implementation accelerates the same mapping. The following argument is conditional on a valid active row carrying a registered digest. A wrong packet, untrusted incoming code or unverified source must not use the shortcut.

Let y be the finite delivered binary16 number. Let h be its bin spacing, at least 2⁻²⁴ for subnormals and zero. Let g be the nearest BF16 number to v, where v is the FP32 difference of y and the current FP32 displacement d. At zero displacement convert y directly. For encoding take g to be the actual input. Let a be the smaller distance from g to either neighboring source, with g normal and away from underflow. In the common case it is one BF16 bin spacing. At an exact power of two choose the preceding bin's spacing. For s the unbiased exponent of the binary32 predecessor of |g|, a = 2^(s−7). For zero, signed zero, out-of-domain guesses and tiny numbers fall back to the exact search. The valid comparison thresholds below are far above the subnormal range of BF16.

## Tests

* If a ≥ 2h, there is at most one original for an unchanged y.
* If a ≥ 4h, there is at most one original for the two-word output cell containing y.

These criteria suffice to decode a registered word without testing its neighbors. The unrounded sum of any source x producing y is within 0.501h of y. This includes the first rounding to FP32. Indeed, the ordinary rounding interval has half-width at most h/2, and the FP32 rounding error even at a bin boundary adds less than 0.001h. If y holds a carried bit, the conventional word is at most another h away. Both adjacent words in the same output cell have the same exponent. The bits of their signs agree, including cells touching zero.

In the unchanged case |x − v| ≤ 0.501h + 0.001a. To see the second term, v is in the BF16 rounding interval for g, so |v| ≤ 258a. FP32 subtraction has error at most 2⁻²⁴ times the magnitude of the exact difference plus an absolute subnormal term of 2⁻¹⁵⁰. Here a ≥ 2⁻²³. The bound is smaller than 0.001a. Under the first test the sum is less than a/2. If any x other than g were the source, rounding v to g would require |x − v| at least half their separation, hence at least a/2. This gives a contradiction. Under the second test use 1.501h + 0.001a instead, still less than a/2. The same spacing argument proves uniqueness on encoding directly by taking the full width of the possible intervals.

The registered menu has at least 2,948 more donors than bits required **on every row**. With 3,072 columns, the last occupied donor is therefore in the first 124 columns. Use the stronger test on the first 128, and the weaker test beyond them. The comparator with a separate stream never needs the stronger test. If an exact search is necessary, derive the inclusive and exclusive bounds by monotone inversion as in the scalar reference. Neither low-bit locations nor extra indices are retained for the embedded code.

## Costs and conditions

Each thread gets an equal contiguous slice of the three sites. For the separate-stream arm, each slice has its own bit sequence in row order, with its own length. Use two alternating stream buffers to avoid overwriting unread indices. Charge both reserved capacities and give the packed single-stream size as a better storage bound. For the embedded arm a temporary array of low bits lives only within the row. Include all row tiles and tree workspace. No sharing of one arm's buffers with the other is required.

Pipeline verification uses SHA-256 leaves covering consecutive groups of 32 rows. A site root hashes the ordered concatenation of its 72 leaf digests. Compare the three roots, the active mask and the external stream digest when relevant. Reconstruct these roots independently with Python, retaining the existing flat digest as a second commitment. Do not equate tree roots with flat hashes. Establish source and destination membership during registration. The registered method cannot admit an arbitrary new packet for the cost of a warm switch.
