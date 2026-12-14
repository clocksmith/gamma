# Keeping trained responses while protecting a set of inputs

Work at the query projection of the last layer. The subsequent gates, two causal convolutions and readout allow the last decision to depend on seven query inputs per record. Keys, values, attention bias, sink and the parallel output gate are computed without reading this projected query. An edit to this site cannot change its input. This is specific to the terminal visit. Compare every score to the complete block. A different query can change selected experts.

Let X contain the rows of 336 fitting inputs and H the rows of 112 factual inputs. Stack their transposes to form Z = [Xᵀ Hᵀ]. Write A for a rank-four factor (four rows by d columns), B for the output factor. Seek A' Z = T with T = [A Xᵀ 0]. No evaluation input enters this equation. Repeated rows can make Z rank deficient. Compute the reduced SVD on the column space with cutoff 10⁻¹² times its largest singular value. Write P = Z Z⁺, L = T Z⁺. Check L Z = T before making an interpolation claim. Incompatible requests have no exact answer. A new factor for training on these states need not protect a single new state.

## Two Euclidean optima

Every solution is L + D with D P = 0. The summands are orthogonal. Thus L has least Frobenius norm. Keeping A(I − P) as D minimizes the distance moved. Merely projecting A onto the complement of the columns of Hᵀ may change the fitting responses.

## The best uniform training response for a turn

Assume G = A Aᵀ is positive definite. A rotation of the d input coordinates preserves G. Conversely, any two such factors with the same G differ by an orthogonal map. If d exceeds the rank, there is a spare coordinate on which to reverse orientation if necessary. A proper rotation therefore suffices. For requested fraction t in [0,1], the row Gram of t L + D is t² L Lᵀ + D Dᵀ. With at least four free directions, feasibility is exactly

    G − t² L Lᵀ ⪰ 0.

The largest t is min(1, 1 / ||G^(-1/2) L||₂) with the spectral norm, and t = 1 at L = 0. A Cholesky whitener in place of the symmetric inverse root gives the same singular values because the whiteners differ by an orthogonal factor. A unit response above that bound is impossible regardless of search. At t, let S be the positive square root of the remaining Gram. All valid D can be written S V, with V Vᵀ = I and V P = 0. For a singular S extend the active frame in the kernel arbitrarily. Minimizing distance to A is maximizing tr(V (A(I − P))ᵀ S). The answer is the polar frame of S A(I − P) inside this kernel. The implementation uses QR for the span of the residual rows and an SVD in that small space. The achieved inner product must equal the nuclear norm.

## Construct the phase changes independently

Whiten the starting and final factors by the same lower Cholesky factor of G. The rows are unit frames. Align corresponding rows in order, leaving previously aligned rows fixed. Given current and target unit rows u and v, take the plane through u and the component of v perpendicular to u. Multiply its complex coordinates by cos θ + i sin θ with cos θ = u·v and sin θ nonnegative. Aligned rows require no step. Antipodal rows require a half turn in any free plane containing u and perpendicular to previously aligned rows. There are at most four such turns. Apply the same operations to the original unwhitened factor and check the target. Check reverse application too. This is a floating-point check of an identity. The bit-exact claim applies only to subtracting a regenerated integer change on the deployed grid.

## Limits

The singular-value and residual tests are numerical. Turning the **trained factors** produces another rank-four adapter. It does not prove the user's decision rule intrinsically requires rotations. Label-free restoration of the perturbation on observed states leaves out-of-sample behavior unconstrained. Scaling by the reciprocal t preserves the interpolated response and forfeits length preservation. It is a separate ablation.
