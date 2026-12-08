# Three-arm matched-state proposer decomposition on handwritten digits

## Claim and scope

This follow-up decomposes the matched-state proposer comparison from the earlier two-arm handwriting study (`../writer_digits_matched/`) by separating two distinct effects that the binary comparison conflates: (1) whether replacing the initial identity proposer with the already-learned proposer at the fork helps or hurts, and (2) whether continuing to update that learned proposer after the fork helps or hurts relative to freezing the learned proposer at the fork. Conditioning on the same single writer-disjoint handwriting task, classifier architecture, common prefix, and post-fork training horizon, inference over 48 fresh training seeds asks both questions separately under reset and retained outer momentum.

## Disclosure of follow-up provenance

This experiment is a direct follow-up designed, authored, and executed on the same physical host after observing the outcome of the two-arm `writer_digits_matched` run. It generates 48 fresh, distinct `uint32` confirmation seeds strictly disjoint from `PILOT = 1487215` and from all 48 seeds in `../writer_digits_matched/holdout.json`, while reusing the official 1,797-image UCI Optical Recognition test file (`optdigits.tes`) that was already scored in `writer_digits_matched`. It is therefore a sequential same-split follow-up rather than an independently blinded first look at the test split.

## Before measurement

Freeze `PROTOCOL.md`, `build.py`, `score_confirm.py`, `SCORE-FREEZE.md`, `holdout.json`, and `train-seeds.json` into `FREEZE.sha256` before any experimental training or scoring runs. Run training using one CPU core, one BLAS thread, and exact metered oracle accounting (`ORACLE`). Nonfinite weights, incomplete arms, budget mismatches, or input digest mismatches invalidate the run.

## Inputs and interventions

Use UCI Optical Recognition of Handwritten Digits, DOI `10.24432/C50P49`. The official training set contains 3,823 samples from 30 people (`SHA-256` `e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd`). Reserve all 1,797 samples from 13 different people (`optdigits.tes`, `SHA-256` `6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8`) exclusively for `score_confirm.py`. Divide 64 coordinates by 16 and append a bias. Shuffle the training file once with seed `15485863`, using the first 3,072 images for optimization and the remaining 751 for rate calibration.

A fixed separate calibration seed (`1487215`) produces the pilot parent after 16 common prefix updates (`rate = 0.025`, `evolving` proposer). Each crossed cell is evaluated across the four candidate rates `[0.005, 0.012, 0.025, 0.05]` on the 751 validation examples, and one shared learning rate minimizing the equally weighted mean validation negative log likelihood across all six crossed cells is selected (ties broken in grid order). Each conventional baseline (`tuned_adam`, `tuned_sgd`, `tuned_lbfgs`) selects its own rate over four candidates under the same validation budget.

For each of the 48 fresh confirmation seeds, 16 common prefix updates produce one frozen parent state `(w, phi_fork, inner, outer)` with two 1,536-example training halves (49,152 example gradients). Ten arms branch from this identical state:

- `static_parent`: copies `w` and spends 0 post-fork gradients.
- Six crossed `3 x 2` arms spending 24 post-fork updates (73,728 example gradients each), updating both `w` (scaled by `exp(state.phi)`) and `phi` (via one-step hypergradient with `lr_outer = 0.025`, clipped to `[-1.5, 1.5]`), differing only in the proposer preconditioner `proposer_scale` applied to the normalized outer velocity and whether outer velocity is zeroed at the fork (`reset`) or carried (`retain`):
  - `identity_reset`, `identity_retain`: `proposer_scale = 1.0`.
  - `frozen_learned_reset`, `frozen_learned_retain`: `proposer_scale = exp(phi_fork)`, fixed at its fork value across all 24 steps.
  - `evolving_reset`, `evolving_retain`: `proposer_scale = exp(state.phi)`, updated continuously at every post-fork step.
- Three conventional baselines (`tuned_adam`, `tuned_sgd`, `tuned_lbfgs`) starting from `w` with identical 73,728 example-gradient budgets including rejected line-search trials.

## Primary estimands and rules

Compute held-out mean natural-log loss per seed and arm on `optdigits.tes`. For any ordered comparison `reference -> intervention`, report the paired relative reduction `(loss[reference] - loss[intervention]) / loss[reference]`, median across 48 seeds, exact two-sided order-statistic interval `[16th, 33rd]` (`>= 98.67%` marginal coverage; `>= 97.34%` simultaneous coverage across a two-policy family by Bonferroni), wins/losses/ties, and one-sided exact sign-test p-value (excluding ties) with Holm adjustment across `(reset, retain)` at family `alpha = 0.025` and practical benefit threshold `+/-2%`:

1. **Family A (`identity -> frozen_learned`)**: Effect of using the already-learned proposer from the prefix instead of the initial identity proposer, without continuing to update the proposer itself.
2. **Family B (`frozen_learned -> evolving`)**: Effect of letting the learned proposer continue changing after the fork relative to keeping that learned proposer frozen at its fork state.

Secondary comparisons report `identity -> evolving` (replication of the original 2x2 contrast on the 48 new seeds), `static_parent -> evolving_retain`, within-arm history effects (`reset -> retain`), proposer-by-history interactions (`retain - reset`), and `tuned_* -> evolving_retain`.
