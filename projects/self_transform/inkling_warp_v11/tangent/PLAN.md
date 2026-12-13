# Can rank one reproduce the effects of a high-rank edit?

The [matrix calculation](../extent/README.md) bounds the error of any rank-four approximation to one projection change for all CS01 sign programs. The random control also passes that test. What remains visible on the keys and through the decision map? Fix this development diagnostic after seeing the matrix result and the ongoing solo exactly-two fitting scores of the first recurrent control. We have not seen any paired-program fits. The [CS01 comparison](../coupling/PLAN.md), its fitting algorithms, scoring gates and data exclusions remain unchanged.

## Contrasting predictions

Consider the 48 **fitting examples only** in each of the five groups. Duplicate shared positions at the last projection of layer 23 as in the paired study. For example i and one of its final seven positions t, let kᵢₜ be the input to that projection and gᵢₜ the reverse derivative of the YES-minus-NO margin with respect to that position's output. Take each recorded FP32 number as the exact binary rational it encodes. This defines a particular first-order model of scores. No claim about exact differentiation of floating-point arithmetic or through a route change.

For a projection change D, the linearized response is

    L(D)ᵢ = Σₜ gᵢₜᵀ D kᵢₜ.

Fix u to the physical output-row direction of CS01. In units of 2⁻³⁸ this is the integer row step multiplied by the integer row peak in units of 2⁻²⁴. For a restricted change u vᵀ,

    L(u vᵀ) = H v,   Hᵢ = Σₜ (gᵢₜᵀ u) kᵢₜᵀ.

If H has row rank 48, then for **any** weight edit the 48 linearized scores can be matched by a rank-one matrix at this site with this fixed output factor. This requires unconstrained real input coefficients. It says nothing about matching all hidden responses, finite decisions, norms or generalization. A shortfall on any group blocks the joint full-rank statement. Certify a lower bound using a nonzero minor modulo 65,521, computed directly on the stored factors, never on a previously rounded product. All denominators are powers of two, hence units. Use the first linearly independent columns in order. A failed modular certificate alone cannot establish real deficiency. Record and independently check each minor and its nonzero determinant.

## Which level loses the effect?

Apply these further diagnostics to the actual endpoints of **all three** CS01 shapes on all five groups. No selection or optimization with these results. Require their seals, the original fitting inputs, the original starting weights, and the same library versions as the CPU study. Use the physical Q16 displacement D, before conversion of the changed projection to a computation view.

1. For the matrix K of all 336 key columns, report the optimal rank-one and rank-four relative residuals on D K. The response truncated to r terms by its SVD can be realized by projecting D onto the r leading left vectors. Thus this optimum is over changes to the weights, even if K has dependent columns. Report norms and numerical singular values separately. A rank-four residual as high as 10% on all five conditional fits would establish a substantial observed discrepancy at this intermediate level. This floating-point test has lower standing than the exact weight and rank certificates.
2. Solve H v = L(D) in FP64 by a minimum-norm SVD solve with relative cutoff 10⁻¹². Check source norms, first-order residual, actual singular spectrum and required physical norm relative to D. Relative residual above 10⁻⁷ or numerical rank below 48 blocks numerical interpolation on that group. Do not restrict the competitor's norm. A huge required change limits the practical meaning of the match.
3. Compare the finite change at the actual fitted weights to this rank-one adapter evaluated through the same layer. Report output disagreements, absolute margin residuals and relative errors, also versus the original linearization. Verify base and actual endpoint scores against the complete fitting forward pass and the saved CS01 fitting scores to 0.001 and identical decisions. Hash intermediate states and check exact restoration. This is an explanatory approximation that uses the editor's fitting-time derivatives. It is **not** a separately trained comparator or a new accuracy trial.

Use one six-thread CPU model on Jupiter after CS01. Require 55 GiB available on entry and preserve the memory guard. Bound each group to 30 minutes. Release code, input hashes, modular certificates and scalar checks only. Do not publish checkpoint or hidden tensors. No validation inputs go through this experiment. No access to independent records, no new gates for GPU runs and no competitive claim from this analysis.
