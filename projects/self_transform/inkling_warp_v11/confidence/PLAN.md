# Retain the margins and estimate the cutoff without validation labels

This secondary development check follows inspection of the first narrative results and the [hard-answer bounds](../ceilings/README.md). It cannot change enrollment. No new task, trained weight, held-out input or GPU is involved. The 128 development evaluation items have known answers. No claim of an independent test applies here.

## Why this can fail

The written rule completed 27 of 64 development pairs given binary factual answers. Even the best four Boolean rules on these answers could complete only 31. The existing factual score, retaining confidence, orders 49 pairs. Knowing all answers would let us pick increasing thresholds completing 39 pairs. Those cutoffs are inadmissible for prediction. The extra rankings may be too poorly calibrated for any usable improvement.

## Fixed procedure

Ask exactly the same factual questions on the 192 fitting reports, 48 for each policy. Strip all answer keys, pair membership and event codes from the runner's input. Score all 624 questions in the same two-site Q16 CPU reference, prompt and layout limit used in the original validation pass. Reuse the published 416 validation predictions. No alternative reader, change of wording, temperature or selection of a subset.

For each report compute the difference between the maximum summed margins for a YES assignment and for a NO assignment as defined in judge_facts.py. Estimate a single offset separately in each task from the 48 fitting scores only, so their fitted sigmoid probabilities sum to 24. The assignment of YES to fitting records plays no role. The study uses the known balance of these constructed examples. A deployment with a different prevalence might not benefit. Apply exactly that offset, then answer YES for a strictly positive adjusted score.

Require **more than 31 complete validation pairs in total**, and **strictly more than the hard-answer ceiling on two or more policies**. Otherwise the claim fails. Report per-policy item accuracy, order, complete pairs, offsets and all corrections and regressions. The interval-overlap oracle is descriptive. The 624 fitting questions are additional preparation. Validation still takes 416 questions for 128 cases and competes with ordinary prompting. A pass would indicate that hard decisions lose usable information in this setting, without establishing a learned weight specialization or any superiority claim.

Use six Jupiter CPU threads, allow 45 minutes after setup and respect the existing memory guards. Record logical tokens, shared-prefix nodes, scoring time, peak RSS and both projection hashes. Check the independent scorer on the second host. No changes to either v11 panel, no training on those panels and no access to their independent data.
