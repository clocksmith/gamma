# Predicting payload size and compute cost

These modules support an offline experiment on independent blocks. The
[search protocol](../E1b.doc.jsonl) measures real archive bytes. This model uses
per-candidate payloads and estimates time from recorded traces. Its tests
use synthetic data only.

* `features.c` computes byte and conditional entropy, byte classes, markup
  density and repeated substrings at several distances. `features.mjs`
  compiles it, batches local slices and adds an optional raw DEFLATE probe.
* `cost_model.mjs` fits ridge regressions to bits per byte and log time per
  byte per candidate. Standardization uses the training set. A separate
  calibration set supplies a one-sided lower bound. A candidate with too few
  calibration examples stays eligible for exact evaluation. At 2% nominal
  error the minimum is 49 distinct calibration blocks per candidate.
* `runPrunedBlockSearch` skips a candidate if its lower bound exceeds the
  best measured payload including a safety margin. The bound can fail on
  new text. Measure actual winner recall, including index ties, on a separate
  evaluation set. A fixed seed selects discarded pairs for audit against
  the final selected winner. Audited candidates cannot change the decision.
* `evaluatePrunedVsExhaustive` checks disjoint block digests, counts exact
  matches and equal-size alternatives separately, and reports estimated
  time and payload regret. Promotion still requires measured wall and CPU
  time, wire framing, independent audit and exact decode on a frozen range.

Run `node --test model/test_model.mjs integration.test.mjs` from the parent
directory. The integration fixture supplies real compression timings,
integer payload sizes and matching feature records for 128 generated blocks.

## Live fixture

`live.mjs` takes an in-memory buffer and one ordered portfolio. With a
model it measures the predicted leaders, then runs every remaining arm
whose lower bound could beat the best measured leader. The selection uses
only the first batch to set the threshold. The offline simulation uses the
same two batches and audit sample size. A measured run governs any speed claim.

The model binds the training recipe and codec runtime. Each block digest
must be absent from training and calibration. The selector writes the
archive before it measures sampled skips. It then decodes through the
original MCS1 decoder. Only the comparison step sees both sets of results.
It checks every measured payload hash, skipped set, audit count, exact
winner index and archive cost. The synthetic test prints measured timings.

CPU time adds driver CPU and each worker's process counter through
response emission. The memory estimate adds peak driver RSS to the larger
of the sequential native and Python worker peaks. A blind protocol must
also cover shutdown and resource use by any build or training steps.
A separate reviewer must reproduce the discarded-pair audit. No sealed
range is opened by the tests.
