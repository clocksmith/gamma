# Can a program reuse its own coefficient bits for the next turn?

Prospective development study. Earlier [calibration](../phase_response/README.md) chose a radius-dependent phase but a simpler program bought more coefficient precision at the same rate. The [rank test](../response_rank/README.md) also showed that the selected code did not set an unreachable target on all releases. A [separate test](../radius/PLAN.md) of pure rotation on live cells is running. The experiment here changes how the adapter program is encoded. A rotation of the factor coordinates and a rotation of the starting model weights have different effects.

## Mechanism

A pair of real coefficients is one complex point. At b bits per coefficient a path consumes 2b bits j and emits a point depending on that symbol and the previous four bits s. It then appends j to the state and keeps its low four bits. The initial state is zero. One symbol does two jobs. It specifies the present coefficient pair and helps select the next map. Finding the best path requires looking ahead. Decoding, including on undo, is deterministic from the packet. A change in each factor is followed by the **same** integer translation used in the earlier control. No complex arithmetic or path search during model inference.

The path uses rates 1, 2 and 3. Include all three even if one fails. Each rate uses a 16-state trellis with 4, 16 or 64 outgoing symbols per state. Before any learned map use a fixed permutation of the centers within each state and fixed signed coordinate permutations. This gives the simpler controls a freely changing orientation too. A learned program has 84 pairs of signed 16-bit centers at units of 1/4096, and up to two signed byte coefficients per state and rate, at units of 1/64. The three rates together use at most **432 shared bytes**, separate from each specialist. Include decoder code, fixed constants and any expanded table and path memory in the ledger. The 512-byte restriction here is on the **shared low-rate parameters only**. The per-projection program is held at 21,760 bytes as in the earlier experiments.

## Synthetic training, before fitting public factors

Compare the following seven functions. Each output coordinate is rounded to a signed 16-bit number at units of 1/4096. Use integer arithmetic for the normative decoder. Write a,b for the two state parameters, and z=x+iy after the signed permutation.

1. **Fixed** uses the center as given.
2. **Diagonal** multiplies coordinates by 1+a/3 and 1+b/3.
3. **Phase** multiplies z by (1+it)/(1−it) with t=a. This is an ordinary unit complex turn.
4. **Twist** uses the same formula with t=a+b(|z|²−2)/(|z|²+2). This is a radius-dependent turn.
5. **Lift** adds a·2y/(1+y²) to x, then b·2x/(1+x²) to y using the new x. It is an alternating nonlinear shear.
6. **Shared** stores 128 unconstrained point pairs in 512 bytes, addressed across all three rates by fixed balanced shuffling with signed permutations.
7. **Free** fits an independent center per transition, 5,376 bytes for the three rates. It receives a larger shared budget.

Train on generated vectors only. Half the rows follow a standard normal law and half a unit-variance double exponential. Normalize each row to RMS one. Use fresh minibatches, all rates, the same 96 Adam steps per function with a cosine schedule, and deterministic seeds. Use an exactly minimized discrete path at every update, straight-through gradients through the finite coefficients and the decoded table, treating selected edges as fixed. Check the objective on the actual integer table after training. Check path optimality by exhaustive small examples, gradients away from path changes on a continuous model, decoding by an independent arithmetic implementation and rejection of malformed programs. Compare training costs and stored sizes. No retuning on scored examples.

On independent generated sequences report the squared error at each rate separately for both distributions and equal-weight geometric means across the six cells. Select one of phase, twist and lift by the smallest mean, with that tie order. Freeze its name and every table before testing these functions on public factors. The synthetic hypothesis requires lower mean error than fixed, diagonal and shared, while coming within 5% of free. A failure rejects synthetic superiority. A second study of real factors is useful regardless because tails, alignment and the product objective differ. No transfer to new projection types unless the chosen method also meets the real-adapter criteria.

## Real adapters

Use all nine pinned attention-only adapters and layers 11, 17 and 23 of the [existing study](../complex_budget/README.md). No prompts, sealed cases, new model calls or GPUs. For each method allow its path as an alternative to each of the earlier scalar, vector and polar choices. Do not cherry-pick components from different path methods. Use the same allocation, packet size, head turns, finite least-squares responses, five optimization sweeps and grid as before. Compare each decoded packet on the actual Q16 row arrays with its full unrounded public update. Reject any failure of bounded preflight, exact reapplication or exact restoration. Report per-arm changes and per-source errors. Repeat with the ordinary code without any path and require exact agreement with its earlier deployments.

For the selected program, pool squared errors and energies over all three sites within each release. Group the three harness-hub releases as one publisher by averaging log ratios. Require at least **1% lower relative norm error for every publisher** against the strongest of fixed, diagonal, shared, no path and the earlier alternatives chosen per release, and no more than 0.5% additional relative error against free pooled geometrically over publishers. Also show each paired function separately and the size of each actual table. A smaller advantage is insufficient. These are known projections and a test of representation, not independent decisions, answer quality or a promotion gate. A pass would motivate a separately frozen test on query projections. A failure stops that transfer.

Use one low-priority Mac CPU thread after the previous numerical study. Allow at most one hour of synthetic training and two hours of public factor comparison including downloads. No cache of public factors on disk. Report any changes to the plan separately from the original results.

## Closest comparisons

[Trellis-coded quantization in QTIP](https://arxiv.org/abs/2406.11235) already uses a bit-shift trellis for neural weight compression. Its design motivates the shared and free controls. They are local controlled comparisons, not a reproduction of the published system. [LoRAQuant](https://arxiv.org/abs/2510.26690) already uses singular directions and mixed bit widths on adapters. The narrower question here is whether fitting a compact family of conditional complex functions is useful when all its competing paths have the same topology, coefficient stream and optimization budget.
