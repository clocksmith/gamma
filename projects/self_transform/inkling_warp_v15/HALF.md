# Does expert adaptation become reproducible only late in the loop?

**A change to the last twelve recurrent expert decisions might carry the skill without the damage of changing both visits.** With two training orders the full pre-sigmoid table solved 15 functions each time. The first order kept every factual answer. The second lost keep-01. This contradicts the robustness requirement for the full recipe regardless of order three. Preserve that failure.

Before observing the third table, the first two signed-byte tables had cosine 0.763 overall and per-row cosines of 0.482 on the first receiving layer and 0.903 on the last. That is a post-hoc clue. Distinguish repeatability of a fitted direction from its effect in a live model. Use **no new training** and no selection by factual retention.

## Prediction

On the unseen third *training order*, compare its normalized signed-byte rows to both earlier orders. Define early and late as visits 18–29 and 30–41 in zero-based block order. The two groups use the same physical twelve layers. Predict the average cosine of corresponding late rows exceeds that of early rows by 0.06 for **each** new pairing. A row with zero norm counts as zero. All functions themselves are known development material. No claim about new examples follows.

## Intervention

Use the three floating-point tables already chosen at step 8 or 16 by the [original validation rule](ORDERS.md), with no use of the chosen gain grid. Apply a fixed gain of 1.5 to both selection and weighting for all three orders, matching the first two independent validation choices. Encode the same signed bytes and powers of two as [before](BLEND.md).

Give each order four arms. Apply just the second visit or just the third, with the original gain or with the gain multiplied by the ratio of the norm of all 24 rows to the norm of the kept 12. Use the decoded rows for both norms. Round the resulting gain to FP32. Require squared-norm matching within 0.0001% on the rescaled table before applying it. The resulting activation trajectories can differ. Pressure on decisions is not determined by table norms. These are the only gain choices. Keep all 48 visits. The four arms are diagnostics, never a menu from which to choose a winner on development.

Store twelve records with a signed 16-bit scale and 128 signed bytes, an eight-byte header identifying the visit, four gain bytes and a 32-byte checksum. Total 1,604 B. The diagnostic code expands a full 12,288-byte FP32 table, zero outside the active half. Compare changing only these slots to the zeroed reference on all original factual logits. Drop hooks and private histories and require original whole-model and factual digests after each arm. There is no inverse weight write. The original synthesis cost remains due.

## Falsifier

The sole candidate is the **third visit at the original gain**. It must reach at least 12/16 native with all 15 facts in all three orders and at most two functions of spread. A late-specific interpretation also requires two additional successes on average over early at each gain policy, and no lower mean factual retention. If the first order misses either 12 native or 15 retained, skip further orders of the intervention. Run all four first-order arms for interpretation. Do not substitute the rescaled control. Report the three cross-order cosines in either case.

Use the same [CPU and scoring conditions](SMALLFIT.md). Separate execution of order one from the conditional pair. Per order at most 20 minutes, 52 GiB CPU RSS, 2 MiB of new private data. Check HALF.sha256, the input receipt digests and the first two validation choices. Run python3 -Bu half.py NEW_DIR first and, on a pass, python3 -Bu half.py NEW_DIR repeat. Grade on Mars. Recount with python3 -B half_report.py FIRST [REPEAT]. The third order is pinned through the resulting ORDERS-RESULT manifest once available. A positive result licenses direct comparison on new skills only.
