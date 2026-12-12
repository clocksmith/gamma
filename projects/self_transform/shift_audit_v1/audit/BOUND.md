# Deciding a cumulative squared-loss comparison from block endpoints

A recorded design matrix and response sequence are fixed. The counterfactual learner predicts each batch with the regularized least-squares solution on earlier batches. It does not get to see that batch's responses first. The auditor works offline and may use future *design matrices* to enclose the earlier solution. Future responses never enter a prefix right-hand side.

## Derivation

In a block let A and C be the positive definite normal matrices just before and after the block. Let H be the exact normal matrix for the prefix preceding one scored batch, and h its right-hand side. All three include the ridge term λI (λ = 10 here). A ⪯ H ⪯ C because the intervening updates are positive semidefinite. Define

    D = A⁻¹ − C⁻¹
    M = (A⁻¹ + C⁻¹)/2
    r = h − H u
    w_center = u + M r

for any approximate prefix vector u. Inversion reverses the order. Thus −D/2 ⪯ H⁻¹ − M ⪯ D/2. The symmetric middle operator vanishes on the null space of D (use both positive semidefinite differences). On its range, conjugation by the inverse square root of D has operator norm at most 1/2. With e = H⁻¹h − w_center, this proves for any vector g

    |gᵀe| ≤ sqrt((gᵀDg)(rᵀDr))/2 .

For the next batch X,y let z = y − X w_center, g = Xᵀz, a = rᵀDr/4. Expand the squared loss as zᵀz − 2gᵀe + ‖Xe‖². Applying the bound once to g and once per row, with D ⪯ I/λ, gives the enclosing interval

    lower = zᵀz − 2 sqrt(a gᵀDg)
    upper = zᵀz + 2 sqrt(a gᵀDg) + a ‖X‖²_F/λ .

Sum intervals over the stream. When the interval crosses the decision line, pay for ordinary replay. In this implementation the solver starts from the exact left endpoint. For each interior prefix its displacement RHS is the cumulative sum of Xᵀ(y−Xw_left) up to that prefix. The right endpoint factor serves all those RHS columns and gives the exact next anchor. The interior approximations use one right-endpoint step or a few preconditioned conjugate gradient steps. For direction p with Cp = q, compute Hp as q minus the future rows' Gram action on p, using one suffix mask per column. No square prefix matrices are needed between endpoints. Accuracy of u affects width, never validity in exact arithmetic.

## What this establishes

The claim is about combining inverse ordering, shared endpoint solves, masked residuals and a two-sided bound on a downstream decision. It does not claim novelty for order reversal, iterative refinement, batching or retrospective decisions in isolation. Li, Sra and Jegelka already bound inverse forms for downstream decisions via [matrix quadrature](https://optml.mit.edu/papers/mcmcicml_main.pdf). Here adjacent systems share two factors and the output is an interval for a cumulative sequence of losses.

The hindsight baseline is stronger than raw early stopping. [Zhdanov and Kalnishkan](https://arxiv.org/abs/1112.1390) relate online ridge and retrospective loss. In our batch version the increase in minimized regularized objective equals the old predictor's batch loss minus gᵀ(H+XᵀX)⁻¹g, with g = Xᵀ(y−Xw_old). Completing the square proves this by inspection. The total increase can be computed from the two extreme fits. Adding back exact nonnegative corrections for a prefix already rules out some wins. We also test direct block Woodbury updates with and without this shortcut.

The interval is a real-arithmetic result. The code uses double precision with a threshold buffer, checks both ends against an independent numerical oracle, and has no outward-rounded floating-point proof. The proof requires ordered normal matrices and a fixed record. It does not cover feedback that changes future examples, a neural network that changes features across arms, or clipping the predicted rating before loss. In particular it cannot retroactively certify the MovieLens experiment.
