# Same channel, same rate. Can a nonlinear phase require fewer changes?

## Prior observation

The [new compressor](../factor_entropy/README.md) removed the earlier size objection to binary parity codes using three pairs. Also the convenient XOR of the first and last pair and the second and last pair in the [block check](../phase_capacity/README.md) is a weak comparison for movement. Reversing the role of the forbidden symbol on one axis reduces its expected minimum movements from 108/64 to 104/64 per triple. That calculation and a proposed three-trit grouping were inspected before this test. They are a derivation, with a separate exhaustive check to follow.

## Controlled question

Use one unchanged pair or a step on one axis only within the same BF16-preserving interval. Keep every original interval assignment. Compare equally long blocks and **exactly four payload bits per three pairs**. No decoder can observe the old weights. Every label must work at every possible start. Two different observations are allowed.

* The binary encoder and decoder see both within-interval parities per pair. From each start exactly the original letter and its two single-bit flips are reachable.
* The phase encoder and decoder see the three-valued symbol from [the conditional conjugation](../native_library/CAPACITY.md). Every target letter is reachable at every start, costing one scalar move if it differs.

The channel cost is the minimum number of changed scalar words, averaged over uniform messages. To handle the different distributions of observations on a rectangular grid, compare the worst starting point in expectation over shared random choices made independently of the input. A uniform translation of each observed symbol before lookup equalizes that average. Count the random choice explicitly. For deterministic use on real numerical data report the measured costs separately. No claim that these distributions are the distribution of trained weights. A raw lookup can implement the same phase rule. The operating distinction is the observation it computes.

## Tests

1. For three pairs, prove lower bounds and exhibit decoders attaining them on **both** channels among arbitrary functions of the corresponding observations. Independently enumerate the small configurations and check the cost minimum at every label and every start. Compare with the unmodified XOR decoder. Record arithmetic and assumptions even if the difference is negligible.
2. For six pairs, **before any six-pair kernel search**, fix a phase construction. Group triples of six trits by their common additive shifts. Of the 243 three-word orbits, take 26 and recombine them into 39 two-word sets. This gives 217 triples and 39 doubles. All representatives in a class differ on all six coordinates. The expected minimum is 2.83314 moves per byte. Contrast with the best of **all linear** maps of twelve parity bits onto eight output bits that are surjective from every start. Include affine offsets by relabeling. A finite, independently checked coverage certificate is required. If a qualifying binary map ties or has fewer expected moves, reject the proposed gain. Report any remaining gap to bounds that also allow nonlinear binary decoding. Quantify the effect of allowing a move on both coordinates separately.
3. Lock the outcome and selected encoders before trying on active arrays. No further encoding choice from measured active rows. The practical test will carry exactly the same compressed factor bytes, framing and assignment, including the best three-pair comparison required by [the prior decision](../factor_entropy/PLAN.md). A positive finite result is not a practical gain until it survives the change of distribution. Report number of changed weights, error compared with the unrounded target, and timing separately. A result on this channel cannot establish better task decisions, general information capacity, or the necessity of complex arithmetic.

Use one low-priority CPU thread for the enumerator after other numerical tests. No model reads, answers, split selection or hardware spending in this finite study. Keep later numerical data out of the proof. Record any failed checks.
