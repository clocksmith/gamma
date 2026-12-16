# What would a repeated session cost?

Price a fixed program over multiple uses. A peer can receive a working program, train it, or pay for discovering which program to train. These are different bills. This descriptive extension uses the live warm comparison. It followed early timings and makes no change to [the decision rule](WARM.md). It replaces no experiment.

For each complete set of sixteen answers take the average total wall time across the two mirrored orders. Every request includes program binding, prefix restoration, remaining prefill, generation, synchronization, detachment and ordinary cleanup. Multiply by the number of complete sets. Add each of the following one-time charges separately.

1. All three methods already have their own warm prefix. No setup.
2. The program or examples are available. Prepare and save that method's prefix once. Include the initial binding in preparation. Separately count snapshot buffers, saved input IDs and the 32-byte identity, excluding temporary verification buffers.
3. As in 2, plus the sixteen recorded CPU updates producing that program. Fresh is the first attention fit in [BREADTH](BREADTH-RESULT.md). Timed uses the shared rank-one packet from [ST14](../inkling_warp_v14/README.md). Verify its initialization hash as well. Four examples use no optimizer updates.
4. As in 2, charging the full six-fit BREADTH process to fresh, or ST14's sixteen rank-one updates plus the full CPU [visit search](VISITS-RESULT.md) to timed. These different historical costs illustrate the price of trying alternatives. They include control trials and checks that a new deployment might avoid. Neither is a matched search.

Count the positive integer batch counts where a method's modeled cost is at most 95% of **each** other cost. Intersect the two linear inequalities exactly on the decimal input values. This calculation extends the [hypothetical CPU example](PAYBACK-TABLE.md) with measured per-method costs and finite windows. Use it only when the 16 cases all pass for all arms. It tests no controller. It assumes these particular observations repeat at the same price without drift or overlap.

The model is resident. Loading, physical device setup and trial-specific audits are outside these lines. The model and factual checks do not recur per served request. The original ST14 teacher work, initialization fitting and some validation costs are absent. Authoring, example discovery, network, idle time, energy, production eviction and cancellation are unpriced. Time from each device counts equally only in a serial elapsed-time scenario. There is no statement about comparative monetary cost. These projected lines cannot earn a rung.

Run python3 -B gpu/session_cost.py warm01 after verifying SESSION-COST.sha256 and the warm receipts. The interval solver matched direct arithmetic on 1,200 three-arm comparisons, including the neighboring counts at every finite endpoint.
