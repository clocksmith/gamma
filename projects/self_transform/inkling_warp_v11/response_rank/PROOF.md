# A simultaneous lower bound and an attainable rank

Let T = BA be the full update at one site, including the publicly supplied scalar in B. X has one row per observed use and prompt. The target pair consists of an upper limit a on the **sum of squared weight errors** over four sites and b on the **sum of squared response errors** over those same sites. Neither is divided by the model's much larger starting weight norm. The two denominators used to report relative errors in the original comparison are common to both methods. Removing them preserves the comparison.

## Reduction to common left subspaces

For an arbitrary proposed update D, let P project orthogonally onto its column space. Then

    T − D = (I − P)T + (PT − D).

The two terms are orthogonal column by column, even after both are multiplied on the right by Xᵀ. Replacing D by PT can only decrease each squared error and cannot increase rank. Thus the two criteria need just one subspace per site. No assumption is made that reproducing responses on observed inputs determines all entries of T.

Write G = BᵀB, W = AAᵀ and R = (AXᵀ)(AXᵀ)ᵀ. Put a weight p between 0 and 1 on the first criterion. For each site, form

    L = p W / a + (1 − p) R / b
    H = B L Bᵀ.

The combined error for PT is tr(H) − tr(PH). Sum over sites. The global trace is available from the small Gram matrices because tr(H) = tr(GL). For total rank at most k, captured trace is at most the sum of the k largest eigenvalues of the block diagonal matrix with the four H as blocks. In an eigenbasis the diagonal entries of an orthogonal projector lie in [0,1] and sum to its rank. The resulting linear objective is maximized by occupying the k largest entries. Eigenvectors can be taken separately inside each block. Moving rank between sites is allowed and ties across blocks do not change this bound.

If the remaining trace is strictly above 1 for even one p, both original limits cannot hold. At p = 0 and p = 1 this checks the two criteria individually. Failure to separate by this procedure need not establish feasibility, especially with discrete choices of rank across sites. To prove feasibility just exhibit a set of subspaces meeting both limits. For example, if the two energies in one plane are diag(1,5) and diag(5,1), either permits a rank-one fit at error 2. Their average is 3 times the identity. Hence a rank-one fit cannot satisfy both. At error 3 a diagonal line works, although the two coordinate lines still fail.

## Checking the floating proposals exactly

Small numerical eigensystems suggest directions at p = j/64 for j from 0 to 64. Retain both endpoints and the suggested strongest obstruction and upper witness. The floating scores never approve a bound. For each retained p approximate H by V diag(μ) Vᵀ with V = BK. The entries of K and the nonnegative μ are dyadic rationals obtained by rounding proposals. No assumption of correct or separated eigenvalues is needed. With M = L − K diag(μ) Kᵀ compute

    ε ≥ ||KᵀGK − I||_F
    δ ≥ sqrt(tr(GMGM)) = ||H − V diag(μ) Vᵀ||_F.

All products after rounding use unbounded Python integers with explicit denominators. Upper bounds on square roots are obtained by integer ceiling. The residual norm formula holds even though GM need not be symmetric. The nonzero eigenvalues of V diag(μ) Vᵀ are the nonzero eigenvalues of diag(√μ) VᵀV diag(√μ), bounded above in order by (1+ε)μ sorted descending. This follows from VᵀV ⪯ (1+ε)I and the variational principle. For any block diagonal projection P of total rank k, the additional captured trace contributed by all residuals is bounded by √k times their combined Frobenius norm, hence by ceil(√k) times the sum of the δ. Subtract both bounds from the target trace. Every strict comparison to 1 is then exact for the submitted Gram data.

For any selected columns J of V, the projector onto their span dominates V_J V_Jᵀ/(1+ε) in positive semidefinite order. Its captured weight energy is therefore at least the sum over J of the corresponding diagonal entries of KᵀGWGK divided by (1+ε). Replacing W by R gives a simultaneous lower bound on captured response energy. A selection meeting both error budgets certifies an achievable upper rank. The original public factors give a fallback upper bound. Matching lower and upper integers give the minimum. If they differ report both. The replay generates its own dyadic proposals and must establish the recorded interval or a tighter one.

## What if an ordinary adapter can merge and round?

For a matrix with width n and row steps s, a nearest merge has error at most sᵢ/2 on coordinate (i,j). Its squared norm cannot exceed n Σᵢ sᵢ²/4. The analogous response bound is (Σ_j ||X_j||₁²) Σᵢ sᵢ²/4, where X_j is one observed input row. Sum these bounds over sites. The triangle inequality for the concatenated errors enlarges each squared threshold h to (√h + √c)² for its corresponding bound c. Round upward exactly. Any pre-rounding rank satisfying the original constraints after rounding must meet these enlarged limits. This argument even allows inconsistent rounding errors. Feasibility at the enlarged limits alone does **not** give a feasible rounded adapter.

## Connection to the bytes

For the public factors, source activations and actual row steps use their exact binary values. Every increment d in code units is an integer regenerated from a packet whose digest and resulting edited array digest must match the primary study. For a physical increment D = diag(s)d, calculate the weight error as tr(GW) + ||D||² − 2⟨B, DAᵀ⟩ and the response error as ||DXᵀ − B(AXᵀ)||². The calculation avoids a stored dense target. Split large integers into base-2¹⁹ digits. Each partial dot product has at most 3,072 terms, so the sum of the absolute products is below 2⁵⁰. Binary64 dot products of these integer digits are exact with ordinary arithmetic. Join partial sums using integer arithmetic. Check the exact results against the independently recorded float estimates. Publish only small aggregate Gram matrices, scalar errors and digests. The rank check is independent of the fitting code given these summaries. Verifying their connection to the real forward passes requires repeating the pinned acquisition and measurement.
