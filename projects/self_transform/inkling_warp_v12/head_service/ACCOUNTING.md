# What fraction of the clock can the three readers change directly?

This secondary calculation was added after observing [the single-order replay](../phase_service/TABLES.md), during setup of the counterbalanced comparison, before inspecting its numerical times. It changes no run, target or decision. The measured full-window comparison in [the original plan](PLAN.md) is primary.

Let T be a reader's measured ready, BF16 or cold time for a given round. Let G be generation time, and P the sum of the timed portions of its three projection readers within G, including all recurrent visits and unmerged contributions. The intervals are nested and the readers execute synchronously. T − G covers every timed operation outside generation in this window.

If all work outside these measured intervals takes the same time, even eliminating the entire projection body and every non-generation interval can save at most

    (T − G + P) / T.

Report every reader and window, including the maximum over the eight rounds. Also give the shortfall in milliseconds to 5% when the numerator is too small. Recompute from the raw nanoseconds, with the logged projection seconds rounded to nanoseconds as in the main audit. Match the audited totals and require seven site visits per step. Use the calculation only on runs with matching token sequences.

The calculation is deliberately generous. It includes ordinary matrix multiplication and all restoration, even though both have costs. It freezes time in the rest of inference. It cannot bound a different model or runtime, changes to sequence length, work moved outside these intervals, effects on memory locality or variation in other workloads. It is a cost decomposition of these observations. It does not replace the timed comparison or rescue a failed test.
