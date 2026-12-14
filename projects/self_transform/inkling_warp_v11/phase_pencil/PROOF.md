# What a turn can represent in a shared pair of adapters

## Reach of a common subspace

Normalize each full input change to unit Frobenius norm. Denote the two targets by A and B, and the common-width approximations by XFY and XGY. The horizontal concatenation of these approximations has rank at most k, the width of X. Its squared error relative to the horizontal concatenation of the targets is exactly the sum of the two separate squared errors. The best rank-k approximation to the concatenation cannot do worse. Repeat for vertical concatenation, using the row space of Y, and for the individual matrices. Therefore the total error is at least

    2 − min(Eₖ([A B]), Eₖ([A; B]), Eₖ(A) + Eₖ(B)),

where Eₖ is the sum of the first k squared singular values and the second concatenation is vertical. This bound allows arbitrary fitted cores including singular or dense ones, any shared factors and no rounding cost. It holds for the real factor products, even when the coefficients are constrained to a finite alphabet. Subsequent entrywise integer rounding can change the rank. We report those deployed controls separately.

The spectrum of a concatenation can be computed without expanding either full product. Write the normalized targets as X₁Y₁ and X₂Y₂. Reduce the concatenated outside matrices by thin QR on [X₁ X₂] and on [Y₁ᵀ Y₂ᵀ]. Drop the orthonormal factors. Both targets are now small square matrices in common coordinates. This preserves every singular value up to additional zeros. An independent calculation forms the two matrices Xⱼ(YⱼYⱼᵀ)^(1/2), up to right orthogonal factors. The left product of their horizontal concatenation is AAᵀ + BBᵀ. Its nonzero eigenvalues equal those of the much smaller right Gram matrix. Exchange input and output for vertical stacking.

With orthonormal bases U,V fixed, the best cores are UᵀAV and UᵀBV. Given V, the best U uses the first k eigenvectors of AVVᵀAᵀ + BVVᵀBᵀ. The update for V is symmetric. Each step maximizes the captured energy in that one subspace. Twelve cycles in each ordering give a feasible outcome. No global optimum follows. The independent alternative devotes k directions in total to the two tasks, picking the largest k singular values from both lists. This alternative is also feasible in the common-space family by zeroing each unused direction for each task.

## Exact question about two rounded cores

Write P,Q for the two 16 by 16 cores at the end of the better subspace fit, each multiplied by 2²⁸ and rounded to nearest integer with ties to even. A fit to these rounded objects does not eliminate the subspace error. Work with the polynomial

    f(z) = det(Q − zP).

Suppose the leading coefficient is nonzero and all roots are simple. Then P is invertible. Suppose a real representation has P=XDY and Q=XEY with X and Y square at width 16 and D,E block diagonal in a common partition. Each block represents a real scalar or multiplication by a complex scalar. X,D,Y must be invertible. After factoring out the two basis determinants, each real block of E−zD contributes a real linear factor. Each complex block, with multipliers d and e, contributes

    (Re e − z Re d)² + (Im e − z Im d)².

Each such quadratic can supply at most one nonreal conjugate pair. Thus a certificate of 2h nonreal roots requires at least h coupled blocks, even giving the competing diagonal representation arbitrary shared pre- and post-transformations. When there is any nonreal pair, no sum of sixteen real rank-one matrices with different scalar weights for the two tasks can be exact. This statement also holds for a rank-16 representation of the lifted target in the full rectangular matrix. Projecting it back to the small coordinates would supply the excluded factorization.

The bound is attained. Take eigenvectors of P⁻¹Q for real eigenvalues and, for each nonreal pair, the real part and the negative imaginary part of one eigenvector. Conjugate eigenvectors occur in pairs and all roots are simple, so these columns form a real invertible matrix V. Put X=PV and Y=V⁻¹. The first core becomes identity. In the second core, a+bi acts by the real block with rows (a,−b) and (b,a). It comprises a rotation and a scale. This proof over the reals is distinct from the numerical fit tolerance. A real two by two matrix multiply gives the same block.

## A strong alternative with ordinary real arithmetic

Let λ₁,…,λₖ be the roots. Fix k distinct real poles tⱼ avoiding those roots and define

    dⱼ = −∏ᵢ(tⱼ−λᵢ) / ∏ᵢ≠ⱼ(tⱼ−tᵢ).

The products are real because the roots occur in conjugate pairs. For any real u,v with uⱼvⱼ=dⱼ, the characteristic polynomial of diag(t)+uvᵀ equals ∏ᵢ(z−λᵢ). Expand the determinant by the rank-one correction. The two polynomials are monic, and they agree at k distinct poles, which proves equality. Since the spectrum is simple, the real matrices are similar. Use that similarity as a new change of basis. Identity and a diagonal plus one rank-one mixer suffice. For the numerical witness use uⱼ=√|dⱼ| and vⱼ=sign(dⱼ)uⱼ. The eigenvectors before realification have coordinates uⱼ/(λᵢ−tⱼ). This construction can be ill-conditioned. A bad finite reconstruction does not disprove the real identity.

With one extra real axis the rank-one correction itself can be written as another independent dyad, with coefficient zero on the first task and one on the second. Therefore, for any of these simple pairs with a nonreal root, the exact number of independent real dyads is **17** even if eight complex blocks are necessary in the width-16 block model. A diagonal plus one real mixture at width 16 is even closer in storage. All these are statements about finite *targets* and *real* factors. No claim follows about bit-exact finite factors, a minimum numerical error or a task advantage.

## Two checks on the certificate

The first path uses pivoted fraction-free determinants at integers 0 through 16 and exact interpolation in the falling factorial basis. The other path evaluates directly at −1 through −17 by finite-field elimination with column swaps. It verifies the primes by Lucas–Lehmer, uses the product of row one-norms as a bound and requires twice that bound below the product of primes. Agreement modulo both primes for a value in those bounds gives exact integer agreement. Seventeen points determine a polynomial of degree at most sixteen.

The first real-root calculation uses signed Sturm remainders. It removes content only by positive factors. The second uses the symmetric coefficient matrix of

    (f(x) f′(y) − f′(x) f(y)) / (x − y).

At two distinct roots this polynomial is zero. At a repeated root the corresponding evaluation vector is in the nullspace. With simple roots the evaluation vectors form a nonsingular Vandermonde matrix. At a real root the quadratic value is f′(x)² positive. A nonreal conjugate pair, split into real and imaginary vectors, yields a two-dimensional form with one positive and one negative direction. Thus the signature of this matrix counts the real roots. The second checker computes inertia by integer congruences, including the purely off-diagonal case. These tests verify the stored polynomial without input arrays. Recreating the determinant certificate from the numerical factorization requires the pinned data, the quantization convention and replay of the fit.

See [work on ranks of two-slice tensors](https://arxiv.org/abs/0808.1167). The argument here is specialized to simple regular pencils and the explicit comparisons in the [protocol](PLAN.md).
