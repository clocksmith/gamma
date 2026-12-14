# Does the rank-two construction actually work in the deployed arithmetic?

A fitting diagnostic, following the successful column-independence check but before any finite interpolation or measurement of the lower bound. We know the previous [trained readout results](../bithead/README.md). No real-rank proof depends on this check. No assessment inputs, task choice, generalization or comparison of classifiers on unseen requests. No access to any independent set. The [rank argument](../decision_rank/PROOF.md) concerns winners before rounding. [Grivas et al.](https://aclanthology.org/2022.acl-long.465/) discuss attainability of individual classes in fixed low-rank classifiers. Here a correction must realize a specified assignment at 512 given inputs with a fixed residual head.

## Prediction and limits

Squared-distance decoding gives two corrections with **exactly the same real margin** for every ordered pair of contenders. Their maxima differ by a rowwise constant. A common strictly increasing score transformation leaves all comparisons intact in exact arithmetic. A saturating function evaluated at finite precision can erase them. Predict the following three outcomes jointly for the FP32 implementation. Require all three and report which failed.

1. A two-component adapter fits all 512 training winners before the cap, with strict positive minimum gap.
2. At least one winner is lost to a top tie after the actual FP32 cap.
3. With one additional common score, the resulting three-component adapter fits all 512 strictly, both before and after the cap.

No inference of impossibility for other rank-two adapters or other choices of scale. Also test the same factors saved in FP16 and cast back to FP32. This second precision is descriptive. Don't retune if either precision fails.

## Construction and audit

Use the exact archived FP32 fitting matrix H and the same 64 head rows W as the [algebraic check](../decision_rank/PLAN.md). Take one forward matrix product W on those vectors in FP32. Set c to the smallest power of two at least twice (one plus the largest within-request range of the original 64 raw scores). No search over results. For label y and contender j, set a=y−32 and b=j−32. Seek a change in score equal to

    c (2 a b − b²)           for rank two
    c (2 a b − b² − a²)      for rank three.

The second correction leaves the real target score untouched. Solve for all three coefficient functions (2 c a, −c, −c a²) on the 512 inputs in double precision via one thin QR factorization of the transpose of H. Use the minimum-norm solution. The respective class features are b, b² and 1. Balance each column pair by a reciprocal power-of-two scale, rounding the log2 of the square-root norm ratio to its nearest integer. The first two stored components are shared exactly. Save both sets of three components as little-endian floats and halves with no bias. Report the raw factor bytes in each prefix. Include every rank, tie, loss, minimum raw gap, and deviation of raw margins from the predicted gaps. Use one-thread CPU torch FP32 matmuls, including the two low-rank matmuls, followed by 30 tanh(raw/30) in FP32. Break ties in index order. No inference on other inputs.

Compare each readout with an independent rescore of the serialized raw and capped numbers on the second host. Bind all raw scores to the exact unmodified 64-row projection, the archived training packet, the factor files and the implementation. Check the active formula in a separate NumPy FP64 product at the actual stored factors. Require capped values to agree with double tanh to 0.00001, and raw errors against the stored-factor product within a conservative forward bound based on absolute sums and FP32 unit roundoff. Preserve all predictions and document any implementation failure. Reproduction of the actual original FP32 matmul requires the same processor, tensor library, thread count and checkpoint. Charge wall time, process peak and parameter norms. One CPU thread on Jupiter after the rank witnesses, no other timed workload, under 4 GiB, five minutes.
