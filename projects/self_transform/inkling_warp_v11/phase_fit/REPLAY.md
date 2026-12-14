# Replay on the recorded histograms

From this directory run **bash verify.sh** with Python 3.11 or newer and NumPy. This checks identities, reconstructs the tables and repeats the integer certificate verification for every price in every shape and every state. It does not invoke the fitted solver. Set WITH_TENSORS=1 to add the short solver and corruption tests, which require SciPy.

For independent optimization retain the sibling folders, copy this source to a fresh directory beside the original, omit the outputs under prices/ and the file trial.json, and run

    bash replay.sh >replay.log 2>&1
    python3 -B tables_fit.py >TABLES.md

The continuous solve uses all possible classes. If its bound and best available assignment disagree, the integer search uses low-slack columns plus the existing feasible selections. It can terminate with an open interval. A time-limited optimizer may return another certificate or a different width. Always check the proposed prices and explicit phase table before interpreting either endpoint. No new model run or external data download is needed.

The [physical inputs](../phase_many/README.md), [previous decoder](../phase_four/README.md) and [all-group comparison](../phase_groups/README.md) are the units of replay. Confirm their receipts before using different sources. The physical results are from exposed matrices. Each frequency contains all active four-coordinate groups under the earlier counting convention, including those used by the header. The [installation](../phase_fleet/PLAN.md) charges a common header separately and uses an actual fixed payload, so it has a different cost.

The [restart](RESTART.md) retains the 30 earlier price files under interrupted/. Only the new prices/ subtree and the root trial.json must be absent at launch. The fast path uses the API built into the recorded version of SciPy to read the same LP solution once. If a different version changes that API the original run.sh is the slower alternative. Neither SciPy nor the original solver is needed for the arithmetic certificate checker. Solver clocks below are for the complete replay, with the interrupted work charged separately.
