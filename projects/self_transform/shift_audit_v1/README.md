# How much replay does an adaptation audit need?

**A narrow audit timing result against the implementations tested. No Self-Transform Rung 3 credit.** On 24 recorded digit and motion-sensor streams, the faster audit reached the same 24 decisions as independent full replay. It was faster on every stream. On 12 rolling bike-demand streams it kept the decisions right but lost on speed. The earlier experiment on changing user preferences also missed its separate accuracy gate.

These experiments are separate from the reviewed Self-Transform manuscript. They establish neither a new optimizer nor autonomous self-improvement. The comparator continues updating the predictor in every case.

## What the auditor answers

At the fork both learners inherit the same ridge fit. After each batch one refreshes the full inverse curvature used to update the fit. The other keeps the fork's inverse and continues stepping with a declining multiplier. Would refreshing reduce cumulative next-batch squared loss by at least 2%? An auditor reviewing a fixed record can answer without recovering each weight vector exactly.

Within a block, one factorization at each end encloses every intermediate inverse. Use those factors to estimate many fits together, then turn the remaining residual into lower and upper bounds on total loss. If the interval straddles the threshold, replay the stream and charge that time. See the [derivation, assumptions and comparison with prior work](audit/BOUND.doc.jsonl) and [frozen implementation](audit/fast.py).

For example, on mnist_01 the independent reference measured 5,321.60 loss against 5,347.58 fixed. A 2% win required at most 5,240.63. The audit bounded loss below by 5,260.22, already too high to win. Both learners had seen exactly the same examples.

### Limits on interpretation

The fixed-curvature comparator became unstable. Its squared loss reached 5.02 × 10³³ to 7.81 × 10⁴¹ on mnist_09, _10 and _12, the only three digit streams clearing 2%. On har_09 it reached 1.81 × 10¹⁸¹. A runaway denominator makes the threshold easy to clear. Agreement with replay on these decisions says little about adaptation against a competitive stable learner. See the [recorded losses](audit/first/results.json) and [fixed update](audit/methods.py).

The direct and prefix solvers increment the normal matrix and factor it afresh. The comparison also includes block Woodbury. **An incremental Cholesky factor update was never timed.** The ranking against that alternative is unknown. The study is closed at the original measurements.

## Measured results

One Apple Silicon Mac, CPU, seven repetitions after warmup. Ratios are medians of per-stream paired speedups, crediting the fastest tested baseline on each stream. Times are medians in milliseconds for the decision alone. Total includes the initial fit and the fixed comparison, starting from the recorded matrices. It excludes raw feature generation for all arms. Gates were 1.25× audit and 1.10× total, with no incorrect decisions or violated bounds. The cumulative study also required both decision outcomes.

| Evaluation | Reference clears 2% | Correct | Replays needed | Candidate / best ms | Audit speedup | Total speedup |
|---|---:|---:|---:|---:|---:|---:|
| MNIST | 3/12 | 12/12 | 0 | 14.64 / 21.35 | 1.459× | 1.291× |
| UCI smartphone activity | 12/12 | 12/12 | 0 | 19.71 / 27.20 | 1.382× | 1.236× |
| UCI bike demand, sliding | 12/12 | 12/12 | 1 | 28.86 / 27.68 | 0.958× | 0.973× |

The fastest comparison was the hindsight bound plus exact prefix corrections on nine digit streams, direct Cholesky on three and block Woodbury on all 12 phone streams. Minimum audit speedups were 1.390× and 1.356× respectively. All 24 interval decisions matched the independent full solves within the frozen numerical checks. Neither host portability nor a floating-point proof follows. Results are conditional on twelve overlapping streams per dataset. They are not 24 independent datasets or general speed guarantees.

- [Cumulative protocol](audit/PROTOCOL.doc.jsonl), [freeze](audit/FREEZE.sha256), [raw timings](audit/first/results.json), [alternative Woodbury times and bounds](audit/first/additional.json), [independent verdict](audit/first/verdict.json).
- [Sliding protocol](window/PROTOCOL.doc.jsonl), [freeze](window/FREEZE.sha256), [timings and bounds](window/first/results.json), [fused baseline](window/first/extra.json), [independent verdict](window/first/verdict.json).

### Where it stops helping

The sliding test removes old observations as new ones arrive. It changes the dataset, comparator step schedule and scoring loss together. It cannot isolate the reason for the speed reversal. A lower information matrix uses the rows shared by all windows in a group. An upper matrix uses the union, including both edges. The same inverse argument works. For Huber loss use the clipped residual in the gradient and halve the linear and quadratic widths from the squared-error formula by convexity and the unit Lipschitz constant of the derivative.

Here maintaining two factors per group and refining seven times lost against rolling replay in 12/12 cases. On bike_11 uncertainty forced full replay, costing about twice the fastest audit. Computing the two trajectories together and sharing the rolling normal matrix further reduced median total time to 39.10 ms versus 47.20 ms for the candidate (paired speedup 0.828×). Prefer fused replay in that regime. No Rung 4 transfer claim.

## Separate test of the adaptation strategy

On GroupLens MovieLens 100K, the first 300 people form a shared calibration prefix. Each next person's first 5 and 15 randomly ordered ratings support predictions for the same remaining items. Reveal the rest only after both predictions. The coefficient updates use one opportunity per user and identical data, with different arithmetic costs. All six arms share streaming item summaries. The first three rows below start the held-out period with identical coefficients.

| Update strategy | Mean loss | Live improvement over comparator |
|---|---:|---:|
| Refresh curvature (live) | 0.922617 | — |
| Hold curvature fixed and update coefficients | 0.923075 | 0.050% |
| Hold coefficients fixed | 0.930447 | 0.841% |
| Development-tuned Adam | 0.927950 | 0.575% |
| Residual neighborhood | 0.945432 | 2.413% |
| Shrunk bias | 0.955476 | 3.439% |

The two simple comparisons clear 2%. The stronger controls do not. This closes the frozen accuracy test. It is a second-order learning rule equivalent to weighted ridge in real arithmetic. It does not learn its own mechanism recursively. This is not the three-level handwriting intervention.

All four correction arms restored the 16-bit readout after both predictions for 643 users (5,144 vector checks, 471,096 coordinates). The base vector and scratch buffers were retained for verification. The test did not reverse the population learner, train a language model, establish savings from rollback or test retention on earlier users. The full process recorded 151,519,232 bytes high-water RSS on macOS. Cloud/API spend was zero for all studies.

[Ratings protocol](PROTOCOL.doc.jsonl) · [Freeze](FREEZE.sha256) · [Results](results/score.json) · [Timing](results/frozen.timing.json) · [Replay all studies and dataset credits](REPLAY.doc.jsonl)
