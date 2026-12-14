# Do changes to expert membership amplify errors from skipped pairs?

A follow-up on the known eight Hemlock prompts only. The [precision comparison](../precision/PLAN.md) measured a striking difference between the complex program's live projection error and its final score error. For A, rounding *only* changes on a coarser 2⁻¹⁶ grid also decreased the product error relative to skipping, yet increased the request logit error. The first result and its direction are known. This is a mechanism test, with no new task claim or tuning. Do not infer routing from a large logit difference alone.

## Interventions

For each frozen program (A, the learned sibling turn and waves, and Q, the equally sized two-bit low-rank adapter), use its own reference from the precision study. Evaluate the eight prompt ends in their original shared causal tree. Preserve all 48 applications, shared weights, numerical path, CPU thread settings and capped scores. Collect all 128-expert decisions at every unique prefix and step. Use identical FP32 reference controls for each perturbed image. No edit fitting, prompt selection, free generation, altered folds, or new test cases.

For the original skip rule, the 2⁻¹⁶ displacement control and the protected reverse treatment run the following four cells. The reference routes are extracted from the exact FP32 target run. Recompute gate scores and normalized expert weights from the actual hidden state in every cell. Never replace the residual, expert outputs, continuous mixture probabilities or any activation with the reference. Only the selected integer expert IDs may be intervened on.

1. Natural selection on perturbed weights. Require all 8 × 200,058 scores to agree by hash with their recorded native executions. Compare **sets** separately from changes in the internal ordering of the same set.
2. Keep the same perturbed weights but force the target's sets, sorting members by current corrected score with ascending expert ID on ties. This holds membership fixed but keeps changes of summation order.
3. Also force the target's exact ordering. This secondary comparison detects any consequential floating summation effects.
4. On the reference weights impose the natural perturbed sets with current scores and tie handling. This tests sufficiency in the other direction. If sets are identical across all positions the instrumented forward still runs. Results should then agree with the reference bit for bit.

## Falsifier and replay

Require all hashes, all schedule and shape checks, an unchanged 822-tensor model digest and no premature change before step 11. Reconstruct the precise membership changes from the logged integer selections. For **each original skip comparison** require a changed set, at least a 90% reduction in sum of squared score errors relative to the target after intervention 2, and an error vector under intervention 4 within 25% of the natural error vector in Euclidean norm. Check the joint claim only if both pass. A zero-error denominator is ineligible. Record the same metrics for the other two controls, including zero-change cases, without changing this decision. Exclude the earlier score and behavior comparisons from these criteria.

Report individual and aggregate RMS across the full vocabulary, first changed step, count by layer, number of changes on prefixes ancestral to each request, and whether any top token changed. Report the smallest gap between selected and rejected experts at the first divergence and verify stability when imposing an identical route. The observer may store reference IDs, score vectors and comparison matrices in its own workspace. This is an offline causal experiment, not an alternative editing runtime or a speed claim. No saved bytes supply an inverse.
