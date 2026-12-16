# Can a compact external program answer from the prompt alone?

**Try to remove output generation entirely for the six assistant domains.** A comparison against a trained language specialist should include inexpensive readouts that can reuse a single resident forward pass. This control uses the previously captured [Inkling states](FIELDS.md), with no model edit, new forward pass or gradients through the checkpoint. An external program does not establish self-editing or autonomy.

## Model and byte budget

For every position to classify, retain the 2,304-dimensional final state. For the action use the end of the prompt. For fields, compare the final state of each input word against that state plus half of the difference between the next and previous word's states. Repeat the current word at either edge. These are complete prompts. Predicting a field can use later words. Fit on all desks, using either 192 fitting or 256 fitting and validation requests, with no new hidden features.

Subtract the training mean and divide by the root mean squared length of rows. Write this matrix as X, and subtract the column means from the action or field indicator matrix Y. Solve the ridge problem with 0.25 penalty in the dual. For each desk export only the actions in its catalog and tags seen on its own training rows. Fold the centering and scaling into one bias and one vector per label. Maximize the sum of word scores over legal starts and continuations of one to four argument spans. Copy values in order. Predict the action independently. Emit an inert call. Nothing is sent to a tool.

Compare FP32, an ordinary sign per coordinate with the mean absolute weight as scale, the best squared-error ternary code per column (five trits per byte), and a sign program that balances the changes on actual hidden states. When using signs or trits, store one FP32 scale per label. Count eight header bytes, the names and lengths, FP32 intercepts, vectors, scales and a 32-byte SHA-256. Maximum 16,384 bytes for each compact program including labels. There is no per-user codebook. Charge separate storage for each desk. Dense coefficients, runtime arrays, the original [feature capture](FIELDS-RESULT.md) and the decoder have separate costs.

## Does preserving the training response help on other inputs?

Let W be the dense solution and U its ordinary sign approximation before applying the scale of X. For each output column minimize the increase in training objective, using H = XᵀX + 0.25 I. The gain from flipping one signed coordinate u is 4u × ((H(U − W))ᵢ − Hᵢᵢ u). Columns are independent. Choose the best improving bit in each column simultaneously, breaking ties by smallest index. Stop when every gain divided by four is at most 1e-13 or after 512 rounds. This is an outside compression test. No selector training.

Require the balanced version to gain at least four complete calls over **each** direct sign and ternary in both contextual comparisons, stay within two of the corresponding dense result, and reach the prior 48/128 best single feature control once before pursuing this representation. Stop it otherwise. Keep all competitors visible. A ten-point accuracy claim also has to beat the [combined predictor](PAIRS.md). All requests are familiar development data. No reserve access.

## Replay

Run answer_bits.py ARGUMENT_DIRECTORY FEATURE_DIRECTORY with one BLAS thread on Mars twice. Require identical JSON lines. Cap at five minutes each. Check the small quadratic and legal-path solvers against exhaustive alternatives, round-trip each format, and exercise a single-bit error at every byte of four sample packets. Store only the log of counts, digests and case decisions. Recompute with `python3 -B answer_bits_report.py`. Verify ANSWER.sha256 and its dependencies.
