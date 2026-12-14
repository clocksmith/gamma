# Can two separately learned changes agree on a four-way response?

## Diagnostic fixed after raw control scores, before inspecting trained development answers

The [initial test](../service/PLAN.md) asks one specialist to learn which two of A, B, C and D are possible. A letter outside the right pair is wrong. An independently trained second specialist learns the other bit. The written rule scored 55/64 joint development items and eight partially labelled examples after the rule scored 17. In that prompt 63 choices were A. The raw model never chose D. The first full-adapter fit on channel is underway. We have seen its losses and training counts. We have no trained development answers or assessment outcomes. Keep every original admission decision and print this study separately.

For the four actual capped scores write

    z(c,s) = m + ca + sb + csd

where c and s take −1 or +1, corresponding to 0 and 1 in the channel and state bits. The original marginal log odds in the channel dimension are

    2a + log cosh(b+d) − log cosh(b−d).

Thus a specialist can improve its own loss by changing how the other bit enters the result. Compare a score's four-letter choice with the sign of the appropriate contrast, holding the learned program fixed. This is a diagnostic, with ties going to the lower letter. The original decoder remains primary.

### Attribution on every paired score file

For the two solo score vectors A, B, the original O and the actual stack J, evaluate both

    P = A + B − O
    E = J − P.

1. Count joint decisions lost and gained between (i) joining the correct bit of each solo winner outside the model, (ii) taking the channel contrast of A and state contrast of B, (iii) the additive score prediction P and (iv) J. Preserve all the separate predictions and use the same deterministic tie rule. Do not claim the transitions are disjoint causes. Report addition as a diagnostic that would require three scoring calls as a method.
2. For any winning class of P, its predicted margin over the runner-up must exceed max(E) − min(E) for this simple certificate to guarantee an unchanged winner. This is a sufficient condition measured after the forward. Report the number certified and the actual changes. Check every instance. Compute both orders wherever present.
3. For the original LoRA fits and lifted programs report how far each unused contrast moved, how often the task contrast has the wrong sign when the task bit was correct, and the conditional effect of removing the interaction d from P. If more of the separately solved items disappear by the additive prediction than between P and the measured stack, prioritize changing the training objective over adding curve parameters. A correct final answer can hide large cancelling score changes. Recompute with an independent scalar implementation.

### Prompt diagnostic

Use the same eight short fitting rows and order under the same complete rule. Give each example as one observed attribute ("Class family: posting/payout" or "State: pending/failed") in a statement adjacent to its request. Explain which operations count as posting and payout using the fixed grouping. Supply no implied second bit, no predicted letter, no self-generated labels and no changes to test wording. Compare against the frozen partial-letter version and the written rule, with the same 512-token limit and first-choice decoder. Charge the changed context. Report per-class counts and mean accuracy. At least 16 more joint decisions over the original examples and no more than two below the written rule indicate a sensitive presentation control. They do not establish a benefit for examples unless that arm strictly beats the rule as well. No tuning or selecting this prompt after seeing its development results.

### Independent, composable logit targets

Only if at least one full adapter misses its original skill admission, or if the two together miss 48/64 joint decisions, or lose at least four cases that both solo bits solve, try one separate training study. This does not reopen a failed test. It asks whether supervising the **contribution** of each program helps. A new trial uses these same development cases, with no blind access. No exposure to other tasks' supports, ground truth or features. Keep the unedited reference scores for each skill's own fitting inputs and charge the required forward and storage.

For a case with original contrasts (a,b,d), a channel specialist knows only x in {−1,+1}, and a state specialist knows only y in {−1,+1}. Train on the following targets independently, each in the same three contrast coordinates.

    channel  (τx + a/2, b/2, d/2)
    state    (a/2, τy + b/2, d/2).

Equivalently both use half the original centered scores and add one signed contrast. This is the only new objective. With exact targets the additive prediction yields (τx, τy, 0) even if the baseline strongly favors one letter. The joint winner is the correct class by a margin of 2τ. If a learned solo centered score differs from its target by e_A or e_B, the true joint remains correct whenever the sum of the ranges of e_A, e_B and E is less than 2τ. This follows directly by comparing each opposing letter with the desired one. It also holds for noncommuting programs if E is recomputed in each order. These are measured certificates, not guarantees for new records.

Use τ=1.5 capped-logit units and mean squared error averaged over the four centered scores. Preserve all other defaults in [TRAIN.md](../service/TRAIN.md). Keep the same 64 fitting inputs per skill, order, full gradient start, learning rates, independent 24 updates, rank-four and rank-two signed-byte baselines. Preserve the actual main decoding rule. Compare each with the original counterpart. Recover per-bit quality with the unchanged admission rule. For an improvement in composition require both float bits to qualify, joint accuracy of at least 48/64 and at least five additional correct joint answers over the first float sum, and no factual losses in the combined model. Report regressions individually. Include the existing objective and every original control. Admit a paired-program comparison under the new objective only for independently qualifying skills. The comparison must include the best ordinary trained adapter from either objective, a corresponding compact real-valued method, and functional controls. Feasibility on this diagnostic might inform a new design. It cannot count as independent confirmation.

No score on the official test data is authorized by this protocol.
