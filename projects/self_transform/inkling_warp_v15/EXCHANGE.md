# Can one shared feedback vector carry a specialist?

**Fit the messages between visits while leaving all projection matrices and expert scores unedited.** The first [three attention fits](BREADTH-RESULT.md) learned several solutions, with a direction in their value readout that was similar across fits. Here we test a smaller, disjoint place for a direction to act. A [balanced pulse](PULSE.md) applied to a block input drifted on unrelated states. This experiment makes no assumption that changes cancel.

## One program with three interpretations

Keep the frozen CPU graph. Each of the second and third visits to the twelve core layers receives four messages. Before the model computes any of its message gates, call these Q, K, V and M in the residual basis. Each is a weighted mixture of two previous block endpoints at that position. There are **at most two** independent source vectors in the four messages before the operation. No reader of words in the original prompt is inserted.

Learn one signed-byte direction of length 2,304. Divide by 32. Multiply it by 96 individual FP32 gains, one per receiving role and visit. Denote the resulting four vectors for a visit by a, b, c and d. Compare three independent fits.

* Exchange the two pairs of messages using the updated quantities in the last two assignments. Q ← Q + a ⊙ M, K ← K + b ⊙ V, V ← V + c ⊙ K, M ← M + d ⊙ Q.
* Diagonal control. Update each role with its own value multiplied by its vector and added to itself.
* Offset control. Just add each vector to the corresponding role.

The first transformation is triangular in each of two stages. In real arithmetic subtract in reverse assignment order to invert it. On the actual machine we discard transient activations and their caches, remove the binding and check the complete checkpoint and fresh probe logits. We never undo floating-point operations on recorded hidden states. The four learned gates, top eight selection and all 48 block calls are still live. A perturbation can change later selection.

All three packets cost 2,728 B including 8 B framing and SHA-256. The CPU expands direction and gains to 9,600 B and multiplies a new 36,864 B table at each of the 24 calls, reused within that call. There are four additional output arrays of 9,216 B per token there and temporary products in the first two arms. Training retains its backward graph. Count the complete peak RSS. No weight backup.

## Stop rule and audit

Use [the same training and grading setup](SMALLFIT.md), seed 151901. Initial signed vector is a rounded normal with standard deviation 32 clipped to ±127. Zero initial gains must exactly reproduce the factual logits. Quantize the direction on every forward with an identity gradient through rounding. For each arm fit 16 updates with Adam, vector learning rate 1.92, gains 0.05, gain range ±1, norm cap one. Use validation loss alone to choose steps 8 or 16 and then the lowest loss arm in listed order. Require at least 12/16 complete programs and all 15 retained factual answers for that arm to warrant training orders 151902 and 151903. All three must meet those criteria with at most two points spread before using it as a second family. If a simpler control wins on validation, run that control. No claim of exchange-specific leverage unless exchange retains all facts and surpasses both controls by two complete functions or more. An ordinary activation adapter could implement all three.

Check EXCHANGE.sha256 and dependencies. Run `python3 -Bu exchange.py NEW_DIR` first. Only append the chosen mode for the follow-up orders. Same pinned CPU worker, six threads, one checkpoint, 52 GiB RSS ceiling, 75 minutes per invocation, 4 MiB additional scratch. Grade on Mars using only the original open development set. Recount with `python3 -B exchange_report.py LABEL [MODE]`. No reserve access.
