# Does evolving the proposer help when the task keeps changing?

**B adapted slightly better to the current task. C preserved a little more of the original task.** This CPU toy comparison uses the official UCI optical digits split. It is separate from the paper and the earlier audit studies.

Both branches trained the digit classifier and the 650 log step sizes that determine how to update it. Only the multipliers for updating those step sizes differed. B reused the multipliers learned during the shared 32-step prefix. C recomputed them from its current step sizes. Both retained momentum across switches. Both took the same first step from their shared state and ended at distinct states on every stream.

Each stream applied four changes and then revisited all four in a different order. Every branch had 12 edits per task, 96 edits total, with 24,576 training-example gradient evaluations. We scored all 1,797 test images after every edit. The unit is one paired stream. Seeds and orders vary on a single previously used dataset split.

| Change | C wins on mean loss | Median loss reduction from B to C | Order-statistic interval | Mean accuracy B / C | Median reduction in original-task loss |
|---|---:|---:|---:|---:|---:|
| Image rotations or reflections | 3/48 | −0.129% | [−0.141%, −0.094%] | 46.47% / 46.37% | +0.642% |
| Reassigned labels | 0/48 | −0.125% | [−0.151%, −0.109%] | 18.47% / 18.33% | +0.827% |

The intervals have at least 97.07% pointwise coverage under independent schedule draws. The prespecified +2% benefit failed in both families. On revisits, C still trailed by 0.155% for images and 0.163% for labels. Retention compares the two active branches. Both lost original-task performance, especially when class names changed. For labels, mean original-task cross entropy rose from 0.875 at the fork to 2.018 for B and 2.001 for C averaged across task ends.

## What reversed

All 18,432 translations reversed exactly with the recorded integer deltas. Each inverse matched the previous state hash. All 192 full sequences restored the classifier, learned rule and both momentum buffers byte for byte. The largest absolute weight or log-step change was 0.0625. The largest per-edit upper bound on any logit change was 0.249238, rounded up, from the class weight change's L1 norm.

The log uses 998,400 bytes per 96-edit branch, versus 10,400 bytes for one state snapshot. This establishes logged rollback only. The gradient computation itself need not be one-to-one. The step-size update uses an approximate hypergradient through quantization and the magnitude cap. These results cover this particular update and horizon, with modest absolute accuracy under label changes. They cannot rule out other adaptive proposers.

## Reproduce

From this directory run `./replay.sh` for the freeze, toy controls, scorer tests and result checks. Use `./replay.sh --full` for all 96 pairs and comparison of the curves and non-timing traces. The measurements used Python 3.13.2, NumPy 2.2.3 and a single CPU thread setting on Apple Silicon. Byte comparisons can depend on the numerical backend. The data are already in [the sibling study](../writer_digits_matched/data/). No downloads or paid services are required.

[Protocol](PROTOCOL.doc.jsonl) · [Input hashes](FREEZE.sha256) · [Independent score](results/verdict.json) · [Per-step curves](results/rows.json) · [State and timing receipts](results/trace.jsonl) · [Output hashes](OUTPUTS.sha256)
