# Crossed audit sensitivity controls, version 1

This calibration asks whether a matched same-parent comparison detects a known portable update rule and rejects an apparent rule gain caused solely by optimizer history. It tests the signed loss contrast used by the writer-digits study on smooth synthetic cases. The stronger rule is supplied analytically. Passing cannot establish learned self-improvement or estimate detection power for small effects.

## Holdout and execution contract

An independent author freezes 12 diagonal and 12 rotated quadratic cases before execution. The objective is half the squared displacement from a center measured in a symmetric positive-definite Hessian H. Each case is in two dimensions. The smaller eigenvalue is in [1,1.5] and the larger in [3,4] (endpoint tolerance 1e-9). The two stored off-diagonal entries must agree. They are zero for diagonal cases and have magnitude at least 0.1 for rotated cases. All center and start coordinates have absolute value at most 8. Their Euclidean distance is in [1,4]. No pilot, tuning, resampling or replacement of a failed case. The input JSON object has schema equal to 1 and a cases array. Each case has a unique nonempty string id, family (diagonal or rotated), hessian (two rows of two numbers), center and start (two numbers each).

The independent executor runs the frozen control.py with Python 3, the frozen cases JSON path and a fresh receipt path as positional arguments. The budget is one CPU-only run, zero paid compute, 72 common-prefix gradient queries, 24 prefix objective queries, 192 fork gradient queries and 192 fork objective queries. The parent is calculated once per case and reused for both panels. Both rules receive the same public analytic Hessian descriptor. Access to this descriptor is deliberate oracle assistance in the calibration. The runner charges all evaluated gradients and objective values, while the extra two-dimensional matrix algebra is specific to the new rule. No wall-time parity claim is made.

## Frozen rules

Take three plain gradient steps of size 0.1. Freeze the resulting point and final displacement. Fork the same parent into the full two-by-two. Reset discards the final displacement and retain adds half of it to the proposed step. Both use exactly one gradient at the parent and one loss at the endpoint. The fixed rule uses step -0.1 g. The rule panel's evolving label uses step -0.75 H^{-1}g. In the history-only panel both labels invoke the identical fixed rule. Center and start vary across fresh objectives; the rule coefficients do not. The fixed step is deliberately conservative to calibrate clearly separated effects. This experiment does not compare tuned optimizers. All cells report endpoint coordinates so an independent scorer can reconstruct losses.

For an eigenvalue t and its parent displacement from the minimizer, let m = 0.05 t/(1 - 0.1 t). Coordinate residual multipliers are 1 - 0.1 t (fixed reset), 1 - 0.1 t - m (fixed retain), 0.25 (Newton reset), and 0.25 - m (Newton retain). History-only uses the two fixed multipliers under both labels. Relative losses aggregate squares of residuals with positive spectral weights. On the specified spectrum fixed reset is at least 0.6 and fixed retain at least 4/15. The absolute Newton retained residual is at most 7/36, but that coarse bound alone is insufficient to certify the gate. On t in [1,1.5], fixed retain exceeds 0.76 and the absolute Newton retained residual is at most 7/36. On t in [3,4], fixed retain is at least 4/15 and the absolute Newton retained residual is at most 1/12. Fixed retain over fixed reset is at most 1 - 0.05/(0.9 squared) for all t. These bounds imply the prespecified relative-effect tolerances with slack.

## Gates and kill rule

The paired proposer effect is (fixed loss - evolving loss)/fixed loss within history. The paired history effect is (reset loss - retained loss)/reset loss within label. Exact primary requirements apply to **every case**.

- Rule panel, both matched proposer effects at least 0.70.
- History-only panel, both absolute matched proposer effects at most 1e-12 and both matched history effects at least 0.10.
- The receipt must include exactly both panels for all 24 frozen case IDs, all four cells in each row, finite positive losses, a common parent for both panels, and the stipulated query counts.

Stop on any validity or effect breach. Report the failed gate and preserve the frozen run. No reruns after examining outcomes. Compute effects on the independently generated cases using the paper's signed estimand. The independent scorer owns descriptive medians, wins, ties, paired sign tests, simultaneous intervals and its freeze. The analytic separation and per-case gates do not depend on sampled p-values.
