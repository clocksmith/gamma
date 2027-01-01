# Does fitting the recurrent layers change the decision?

The first study tests an unrestricted trained control. The second asks whether a different set of tasks qualifies for the compact program comparison. Both use Inkling 2 Mini on Jupiter CPU. All decisions below are development results.

[First protocol](PLAN.doc.jsonl) · [First scores](TABLES.doc.jsonl) · [CP01 protocol](cp01/PLAN.doc.jsonl) · [CP01 scores](cp01/TABLES.doc.jsonl) · [Reproduction](REPLAY.doc.jsonl) · [Working paper](../manuscript/working.pdf)

## Recurrent adapters on priority tables

Every base answer was YES. The 32/64 score hid zero complete pairs. We trained three separate full-width rank-four adapters at attention outputs 11, 17 and 23, including all three uses of both recurrent layers. Each received eight examples and three full-batch Adam updates. The two required adapters were summed on a fourth task that required both rules. No joint example entered training.

The adapters scored 33/64. They fixed two joint decisions and broke one release decision. Four examples per policy scored 35/64, eight scored 34/64. The explicit rule engine got 64/64. All three losses fell during fitting. This study compares the particular training recipe with two demonstration counts. It does not isolate the recurrent sites, provide a converged upper bound on adapter performance or compare serving latency.

### Could a threshold repair the result?

For opposite-label cases with margins n on the negative example and y on the positive example, a decision threshold t completes both exactly when n ≤ t < y. The pair is recoverable by some threshold iff n < y. The largest number of overlapping intervals is the maximum number of pairs a single threshold can complete. Checking each endpoint suffices, including ties at the lower endpoint only. The same bound holds for strictly increasing recalibrations followed by a cutoff. It need not hold for an input-dependent correction.

[Post hoc calculation](ordering.json) using all validation labels for the bound only

| Stream | Ordered, base | Ordered, trained | Threshold ceiling, base | Threshold ceiling, trained |
|---|---:|---:|---:|---:|
| Intake | 5 | 6 | 3 | 4 |
| Appeal | 4 | 5 | 4 | 3 |
| Release | 4 | 4 | 3 | 2 |
| Joint | 4 | 4 | 2 | 3 |

Across 32 pairs, training corrected six orderings and reversed four previously correct orderings. Even granting each stream its own oracle threshold, at most 12 trained pairs can be completed, the same total as base. The trained joint arm completed two pairs at the fixed threshold. Its count of correctly ordered pairs stayed at four. These are different questions about a classifier. No validation threshold was installed.

### What the gradients tell us

The shared matrix receives the sum of the outer products of the local adjoint and input key across positions and passes. The sum of adjoint norms alone ignores the keys, their correlations, and cancellation. It cannot rank layers by the attainable gain. Removing a key mean eliminates one direct average term on that fitting sample. It does not constrain the mean logit change through a nonlinear tail, and restoring the mean does not guarantee retention.

## Separate CP01 enrollment

The [screen](cp01/TABLES.doc.jsonl) uses 128 fitting and 128 validation decisions. [Independent scorer](cp01/score.py) and [author commitments](cp01/SEALED.sha256) are separate. The author retains 96 unseen pairs and 24 joint items. Their text and keys are outside this checkout. No data were unsealed. The comparison is between two representations of two projections in a CPU reference, with 18,432 bytes of FP32 row scales in the Q16 arm. No native GPU accuracy comparison is implied.

[Rule checks](cp01/controls.py) verify every development answer. In particular, chair plus two others or all three others is equivalent to three of four votes, subject to veto. On these templates all four tasks have direct solutions. A future contest with learned methods would need to charge these alternatives too.

### Which information paid for the improvement?

None of the four tasks passed. Rounding the two sites changed **zero of 128** decisions. The predeclared logistic intercept fit corrected 23 items and broke eight, raising accuracy from 92 to 107 out of 128. It completed 45 of 64 pairs, up from 29. The best possible task-specific thresholds on these validation scores could complete 48, even with all answers known. The base already ordered 59 pairs correctly.

For fixed scores $m_i$, binary labels $y_i$ and one free intercept $b$, the derivative of total logistic loss is

$$L'(b)=\sum_i\sigma(m_i+b)-\sum_i y_i.$$

With both classes present the loss is strictly convex in this intercept and has a unique minimizer. Because there are 16 positives in each fitting set, **reversing every fitting label gives the same fitted offset**. The labels' assignment to examples never enters this estimate. An [independent calculation](cp01/prior.py) reproduced all four intercepts to within 1e-10 using only the margins and known class counts. The corrected and broken records are [listed here](cp01/prior.json). This attribution check was added after evaluation.

The control uses the known balance and 32 support scores per task. It still needs those model calls and an external choice of task. The result does not establish robustness to changing class proportions, nor is it a method for teaching a new rule. It explains how a specialist can appear to learn a rule from demonstrations when it only needs a prior.

### Can the prompts travel in the packet?

[Codec](cp01/cp01_codec.py) · [Actual fitting IDs](cp01/ids.json) · [Recount](cp01/bytes.json)

The measured payloads hold eight fitting prompts, two answer IDs, eight label bits, a binding field, two 4×4 signed int16 matrices, eight more int16 parameters and a truncated SHA-256 checksum. The matrices, binding and scalar fields contain placeholders. The fixed overhead is 48 header bytes, 19 framing and label bytes, 64 matrix bytes, 16 parameter bytes and 16 checksum bytes. A 420-byte cap permits 114 raw 18-bit IDs after prefix and suffix sharing. A 512-byte cap permits 155. The checksum detects damage, without authenticating the sender.

| Eight inputs | IDs after sharing | Plain bytes | Repeated-token references |
|---|---:|---:|---:|
| v8 missing | 105 | 400 | 372 |
| v8 time | 170 | 546 | 436 |
| S1 | 169 | 544 | 431 |
| S2 | 132 | 460 | 407 |
| S3 | 131 | 458 | 376 |
| S4 | 178 | 564 | 440 |

The optional encoding uses one flag followed by either an 18-bit literal or the 8-bit distance to its most recent occurrence. All six decoded exactly without a stored token dictionary. The byte comparison gives no evidence these prompts span useful directions. The same representation can supply demonstrations. Two sites of int16 rank-four factors alone would require 86,016 bytes per cached specialist, or 344,064 for four, before the model, decoder, activations, adjoints, scaling, intermediate products and verification. Neither cold regeneration nor warm switching was timed. The earlier sparse shader's timing cannot be assigned to these records.

### Recurrent dependency unit test

A [small CPU fixture](cp01/mechanics.py) replaces each eligible projection output by a differentiable zero leaf during reconstruction. It measures derivatives with respect to that leaf. Differentiating through a zero multiplier to a projection before the multiplier would erase the signal. The three earlier calls and one later call all use this substitution. Fitting would instead evaluate the unmasked network.

The [fixture](cp01/mechanics.json) checks 32 floating coupling derivatives, regenerated integer factors, six transitions including ABC to BC, and a forced overflow at the second matrix before either write. It materializes deltas for this test. Its fresh direct constructions are verification oracles. This test uses random 12×16 matrices, with no claim of task accuracy, full-model rollback, bit identity between devices or production memory usage. The Q13 factors and signed cores require widened accumulation. A single signed 32-bit accumulator is insufficient for the unrestricted product.

The specialist-quality experiment still requires a qualified trained control. Neither these unit tests nor loss on fitting examples authorize blind evaluation, autonomous dispatch or the strategy fork.
