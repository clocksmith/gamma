# A rank-plane rotation can change the finite answer without changing its target

Consider two active terms of an approximation to an adapter change. Write the residual with these two terms removed as R, and write the terms as XY, with X having two columns and Y having two rows. The solver keeps R in factor form. For fixed full-row-rank Y, the least-squares choice of X is

    X = RYᵀ(YYᵀ)⁻¹.

With this X, the next least-squares choice is Y=(XᵀX)⁻¹XᵀR. Each component can be balanced by a positive scale on one side and its reciprocal on the other. A singular subproblem falls back to the two single fits, with the same number of opportunities to quantize.

## Two fitted angles

Treat each row of X and each row of Yᵀ as a complex coordinate z. Apply multiplication by exp(iθ) to both sets of rows. If the rightward matrix of this operation is H, the change to the real factors is XH and HᵀY. Orthogonality preserves the product. More generally XH and H⁻¹Y preserve the product for any invertible H. The shear and whitening controls use this more general identity and rebalance the result.

For z=a+bi we have

    a⁴ + b⁴ = (3|z|⁴ + Re(z⁴))/4.

Divide each matrix's sum of fourth powers by its squared total energy to give both sides the same normalization. These denominators are invariant to orthogonal turns. Let m be the sum of the two similarly normalized complex fourth moments. The entire dependence of this objective on the angle is

    Re(exp(4iθ)m)/4.

One maximum is at −arg(m)/4. A minimum is π/4 further round. If m vanishes every angle ties. Offer both solutions and the identity to the finite fitter. This is an analytical choice for a surrogate. It need not optimize the actual field error and does not authorize accepting the fourth-power winner unconditionally. The random control uses the same angular separation about a seeded location.

## What is optimized?

Every proposed factor on each side must pass through the finite alphabet and exact path search at its assigned rate. For a two-component candidate, compare the actual decoded product with R, retaining the prior two terms on a tie. For one component and fixed partner b, the corresponding squared-error regression for its left side has scalar Hessian proportional to bᵀb. Scoring squared distance to its unconstrained minimizer gives exactly the same ordering as scoring the product. Repeat for the right side. Energy calculations use the factors and their small cross-products. The [field witness](witness.py) also accumulates the full decoded product against the unrounded teacher, independent of those small products.

One pass offers three alternative encodes on each side of every slot, with all slots visited. Six passes therefore consume 36 vector fits per slot, whether it was in a full pair, a fallback or a single. The observed numbers of accepted proposals may differ. The common initial sweep and precision allocation are outside these 36 fits and charged separately. A more complex candidate can take longer even at this matched count.

## What is reversed?

During installation, the decoder consumes the two finite factors, the static tables and the stored head orientations. At each grid position it adds the nearest integer step for that decoded product divided by the fixed row scale, with half steps away from zero. Removal recomputes the same integer from the same packet and subtracts it. Both operations preflight bounds on every entry before committing. This is a one-to-one transformation on the accepted integer states. The bit identity depends on deterministic decoding and rounding. The optimizer's choice of rank coordinates is already in the factors. No angle need be regenerated on the inverse. The paired basis change operates during fitting only.

The experiment repeats the entire cycle twice per site and method. Restoration concerns the quantized Q16 codes and scales. No reconstruction of the original BF16 bytes follows. Retained teacher products and reference measurements can score an install but are never parameters to the inverse.
