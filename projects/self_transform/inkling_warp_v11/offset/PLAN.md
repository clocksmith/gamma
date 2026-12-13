# Removing a common offset during adapter training

This control tests whether the full model spends its scarce updates on a change one number could already supply. Register it during the public table [revisit](../revisit/PLAN.md). One extended endpoint has been inspected before writing, namely the continued Intake fit of seven correct answers and all four pairs ordered at step 25. We also know the public v10 results. This is a retrospective diagnosis. No new policy, blind case or prompt enters this experiment.

## Precondition

Do not launch the two fits unless the [independently checked attribution](../attribution/PLAN.md) finds a positive loss drop after three original updates with **strictly more than half** contributed by a drop in loss removable by one shared offset per table. Test this on the mean of all three tables. This gate asks what happened between those endpoints. It cannot tell us how the optimizer allocated individual updates.

## Hold the optimizer fixed

Use the same rank-four factors at layers 11, 17, 23, original random A, zero B, seeds, full batches of eight, six CPU threads, constant Adam step size 0.0005, 25 updates and no weight decay as continued. Reuse its recorded fits and validation scores. Verify each model starts with that arm's factor bytes and fitting margins. Run both new objectives on each of Intake, Appeal and Release, alternating which goes first by task. No validation until all six adapters are saved. No early stopping, no further initializations, no GPU. Allow 90 minutes after model preparation and require at least 55 GiB available at launch with the existing 32 GiB in-process guard. Report elapsed wall time, report peak resident memory and factor bytes, and charge intercept solving at every step.

* **Profile** minimizes binary cross-entropy after solving for the optimal common intercept on each full fitting batch. The solve uses scores and the known class balance. The partial derivative with respect to this intercept vanishes, so the gradient of the minimized loss is the partial derivative at fixed fitted intercept. Sum of all margin derivatives must be within 0.000001 of zero on each update.
* **Paired** minimizes the average of softplus((n − p)/2) on opposite fitting pairs. It uses more information because it knows which cases belong together. This is a [RankNet](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/MSR-TR-2010-82.pdf) logistic loss with a fixed scale. It ignores all pair centers. Within every pair the two margin derivatives must sum to zero at the same tolerance. A correct order may still fail to give two decisions at a common threshold.

Both objectives remove sensitivity to a common additive change in the logits being optimized. A weight update can still change the mean score through the model Jacobian. The ordinary fit provides the matched control. Use its own fitting-only offset when comparing it with either new fit. Report raw thresholds as well. All arms see the same model input. An arm uses only its own eight final fitting scores and the known balance to compute one offset per single policy. The joint policy always uses zero. A common fitted offset costs eight bytes in double precision, separate from the 258,048-byte three-site adapter.

## Frozen effect

Score both objectives separately. Require adjusted fitting loss below 0.35 and strict ordering of all four training pairs on each table. Count validation items and complete pairs, listing all corrected and broken items. For transfer require at least three additional complete pairs across the 24 historical single-table pairs relative to adjusted continued, no decline in complete pairs on any table, and at least the sum of the better archived demonstration accuracy per table. Joint complete pairs must not decline. Score the other three earlier settings for context. Retain failures even if the other objective passes. No selection or confirmatory testing from these records.

A positive fit with a negative transfer would show an optimization change can solve the examples given here without establishing that it learns the published rules. Even a positive transfer cannot earn a method advantage. Direct rule execution gets 64/64. The new analysis and all reference comparisons leave the independent narrative panels closed.
