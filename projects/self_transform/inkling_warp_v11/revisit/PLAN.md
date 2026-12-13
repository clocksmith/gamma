# Were three updates enough for the archived priority tables?

The first v10 trial stopped after three full-batch Adam updates. Every saved adapter got exactly four of eight training examples right when rescored. One factor started at zero. The other had zero gradient on the first update, but gradients of the zero factor were nonzero at every site. The origin was not a stationary point in both factors. The three-step run cannot tell us whether more optimization would teach the decision or merely fit the same eight examples better.

## Isolation

A separate diagnostic, only on already public [v10 records](../../inkling_warp_v10/README.md), in a clean directory without any narrative, sealed or new test input. No earlier eligibility result changes. Never use this to select a schedule on a new task. The only fitting records are the original 8 per task. The same historical validation items are reused after all fitting is complete so this is deliberately retrospective. An explicit application of the published tables gets 64/64.

## Fixed experiment

At each of the three original recurrent control sites, keep the same layer, rank, precision, prompt, support, loss and expert implementation as the old comparator. Attention output 11 and 17 are shared across three passes, while 23 is applied once. Run a crossed diagnostic distinguishing initialization from optimizer settings, giving each arm exactly 25 updates. Use positive YES minus NO for YES. Each arm gets the same eight examples in every update with logistic loss, no validation telemetry. Use the predefined training order intake, appeal, release. Rotate arm order once per task to spread warmup. No arm is dropped because of disappointing fit.

| Arm | Initialization | Adam |
|---|---|---|
| continued | v10 seeded A, B zero | 0.0005 constant |
| schedule | v10 seeded A, B zero | 0.005 cosine with L2 0.001 |
| svd | Site gradient SVD | 0.0005 constant |
| both | Site gradient SVD | 0.005 cosine with L2 0.001 |

Seeds 314, 315 and 316, respectively, with Gaussian A divided by the square root of input width. Compute the dense gradient once per task using every position and every application of each shared weight. For each site take the negative rank-four SVD approximation scaled to one percent of the base weight's Frobenius norm. The new initializer changes both the factor basis and the first realized update. It is not an isolated comparison of directions at identical initial displacement. Compute and charge the additional derivative and SVD whenever the initializer is used, even though both SVD arms share that computation in the recorded run. The schedule combines learning rate, decay and regularization. No attribution to any one of them. No change to the step size if the initialization overshoots.

## Checks and falsifiers

* Require the first three original updates to reproduce the archived tensors exactly on Jupiter. Abort the comparison and diagnose a mismatch. Record hashes and fitting scores after initialization, at step three and after step 25. The last score must be a new forward pass. Check the per-step raw norms and losses are finite. Keep every completed trace. Do not enforce nonzero post-update gradients when saturation is the failure being tested.
* A setting repairs fitting only if **all three tasks** reach final binary cross-entropy below 0.35 and all four pairs are correctly ordered per task. A reversal at zero counts separately. If continued passes, three updates were insufficient under the original settings. If another setting passes and continued fails, the corresponding change matters at this budget. If both alone passes, the combination succeeded where each single change fell short. Report both initialization contrasts and both schedule contrasts for each task even if no setting repairs fitting.
* Freeze all twelve endpoint artifacts before invoking the original validation records. Check for transfer on these known items separately. A material improvement requires at least two more complete pairs than the original three-step adapter on **each** of intake, appeal, release and their intake-plus-appeal joint task, and no loss in correct items against the better archived demonstration count per stream. Report every outcome, including all corrected and broken records. Neither gate alone supports an editing advantage or a statement about a blind case.
* Use one CPU instance and six threads on Jupiter. Allow 180 minutes after preparation, 50 GiB of available memory on startup and the existing 32 GiB availability guard. No GPU, no external spend. Include wall time and process high-water memory. Serialize all rank-four factors and optimizer costs separately. Run the independent scorer from a second machine using saved margins. A fresh host may differ at the bit level. This experiment makes a strict replay check on the original host.

The configuration, score code, public data, presumed role of both factors and original tensors are pinned before execution. Neither fitting nor scoring reads a v11 narrative file. No committee of best checkpoints and no tuning on the final task are permitted.
