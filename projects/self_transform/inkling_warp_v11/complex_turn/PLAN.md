# Do the fitted lifts preserve actual two-token answers and refusals?

One CPU reference process on the same resident checkpoint. Use the public [AntiLoop release](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee). It declares the official base, changes every query, key, value, gate and output matrix, and uses rank 32. This was the choice before any function finished fitting in the [weight study](../complex_lora/PLAN.md). No model access to these prompts at design time. The sixteen development requests below have short prescribed answers. They exercise ordinary generation after failure, refusal and success. They are not the publisher's benchmark. The public adapter may have no advantage on these requests.

## Changed variable

Select the complex family exactly once on the nine layer-17 projection targets. Compare to the **best equal-budget control at each site by measured weight loss** from the same fitting exercise. Re-fit those frozen functions to AntiLoop's real output matrices at 17 and 23. Keep the other 118 projection updates intact and unmerged wherever the teacher is used. This measures a two-site substitution. Report the remaining factors, the size of the two replaced pairs, both new programs at 21,760 bytes each, and what must be kept for undo. No compact representation claim for the entire adapter. Repeat the measurement across all unedited projection and scale bytes on return to base. The initial BF16 bytes were quantized, not restored.

Use the following arms in order, in a single process. Same CPU row lattice, tokenizer, model inputs and unrestricted vocabulary. Log any difference in selected source and target packet digests across machines. The CPU solvers can differ across numerical libraries. The family selection, observations per update and step counts cannot.

1. Unadapted base.
2. Complete published unmerged adapter, the reference.
3. The remaining 118 adapter updates only. This controls for the possibility the two tested sites do nothing.
4. A fitted rank-eight linear field in the two sites.
5. The best displacement-only alternative at each site by geometric error, allowing all eight controls.
6. The chosen complex family with every extra function coefficient zeroed **after fitting**. This tests use of the learned functions conditional on their learned factors.
7. The chosen complex family installed in place.
8. The same paired effects computed from the **clean** codes on read with no change in weight storage. All four uses per forward must match the in-place result, including the logits. This is the strongest algebraically equivalent control. It performs extra work per use.
9. The unadapted base after removal. Every generated token and every full-vocabulary logit digest must match the start.

Each merge preflights *both* complete matrices before either write. A failed preflight cannot be repaired by shrinking the change. A single writer holds exclusive access to the sites. Undo preflights both inverses before committing. No saved base projections or dense updates. Hash the entire lattice and scales on every transition, require identical bytes outside the sites and report the costs, including fitting. No interleaving or GPU timing claim.

## What counts

The four allowed strings have two content tokens in this tokenizer. Generate **three** greedy tokens with no constraints and recompute the full causal path each time. Analyze exact first-two-token content, exact termination (the two target tokens followed by end-message), new and corrected errors, a refusal confusion matrix, and complete continuation agreement with the unmerged teacher. Compare the first token and the subsequent distribution only when the generated prefix is identical. Evaluate divergence using both KL and the maximum logit difference. Preserve argmax IDs and hashes on all steps even after an early stop. No syntax repair. A structured policy evaluator with the true status as input defines the gold labels. Such a procedure suffices if a system already has parsed events.

An observed improvement in projected weight reconstruction alone cannot earn a decision advantage. Count a positive behavioral signal only if the teacher first beats the base by at least two exact terminated responses and removing these two sites loses at least one. Then require no new false answers on refusal cases, at least two more exact terminated responses than both trained translation and the strongest geometric control, and at least one loss on zeroing the function. This is an exploratory diagnostic, never a blind statistical result. A readout-only edit can be recomputed after every new token on an unchanged backbone. A whole internal transformation can also be simulated by reevaluating the corresponding earlier layer. Autoregression alone does not prevent an external implementation.
