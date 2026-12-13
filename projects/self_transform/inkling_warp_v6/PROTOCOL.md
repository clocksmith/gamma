# Can a better choice of edits improve a real decision?

The question is whether carrying forward evidence about *how* to edit adds value
when a fixed strategy can already relearn every block. A separate question is
whether writing weights adds anything over scoring the same features outside
the model. A formatter cannot turn a correctly formed wrong label into the
right decision by repairing syntax.

## Frozen test

The independent author supplied 12 alternating refund and delivery blocks.
Each contains two labeled contrast pairs and two disjoint evaluation pairs.
The unit is a customer message. Query labels stay sealed until all eight arms
and external replay predictions are committed. No paired decoding or selecting
a winner within a pair. Single-token YES versus NO, higher native logit wins,
ties NO. No unconstrained text generation. Same Inkling 2 Mini, clean request
state. Four-shot uses the identical instruction and current supports in order.
The deterministic unedited decision is the zero-shot baseline.

For each support or query store the frozen pre-readout vector. For fitting,
multiply it coordinatewise by the difference of the two FP16 readout rows.
Swapping the weights at coordinate j negates contribution j. EX06 packs
a 4-byte tag, 16-byte manifest pin, two 4-byte row IDs, a 288-byte mask
and a 16-byte digest. Apply twice on GPU. Require exact touched-row hashes
after every block and exact smoke logits after reset. Scratch includes
readbacks and a 9,216-byte difference for fitting. The inverse needs neither.
Directly recompute the signed sum externally as a competing implementation.
FP reduction order can break ties. Report any disagreement.

Both editors refit using the same two-fold support cross-validation on each
block. Minimize held-pair logistic loss plus a running prior over nine
strategies. Identity or four signed-margin and swap-count choices, each on
current or all prior same-policy supports plus current. Refit the winner.
Both update priors from zero through block two by 0.65 old plus 0.35 loss.
Then fixed computes the same update but discards it. Evolving keeps it.
Only support losses feed updates. Neither arm sees future support labels.
Alternate physical arm order. No inference from query vectors during fitting.
Run the same controller on scalar decision offsets as a simpler control.
Compare a reset and a cumulative rank-one logistic readout adapter with bias,
four regularizers, two-fold support selection. They consume the same features,
no additional backbone calls. Include their actual smaller fitting cost.
No claim of matched end-to-end latency or equivalence to a deep LoRA.

## Decision before opening

Require three extra correct out of 48 and independent scorer one-sided
block sign-flip Holm p below .025 versus **each** of seven alternatives,
no policy loss versus base, and exact restores. Also report post-fork counts,
pair accuracy, false positives and negatives. Treat p as diagnostic given
history dependence. No population or economic promotion from this stream
alone. If external mask scoring agrees, any win belongs to selection,
not materializing weights. A tie or loss retires this policy on this task.
Compare preparation, prompt tokens, device time and verified switching
separately. Stop on device activity or timeout. Resume only completed
records under unchanged hashes. No selection on held-out data.

## Prior work and scope

[Weight permutation](https://arxiv.org/abs/2407.01033) already studies
learning by reordering weights. [LoRA](https://arxiv.org/abs/2106.09685)
learns low-rank updates. [Transformer²](https://arxiv.org/abs/2501.06252)
and [LoraHub](https://arxiv.org/abs/2307.13269) already address adaptation
through selection or combination. We test attribution in one narrow fork,
without claiming priority for permutation, routing or a new optimizer.
