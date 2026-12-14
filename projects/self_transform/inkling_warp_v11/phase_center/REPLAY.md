# Reproduce the placement comparison

Run **bash verify.sh** for an offline regrade in a complete checkout with Python 3.10+ and shasum. This checks all input and output digests, reconstructs the three finite partitions, recalculates strip budgets, verifies the starting and ordinary merge references, reads all group cost profiles and scores every filled block histogram. It does not rebuild the numerical histograms. Set WITH_TENSORS=1 to add C, NumPy and CPU PyTorch tests. Run [the earlier exhaustive group checks](../phase_groups/REPLAY.md) separately to verify coverage of the decoder class.

The original [four-adapter audit](../phase_many/REPLAY.md) gives the model prerequisites, remote reader, approved source revisions and memory limits. Run in a disposable full checkout without copying any model weights into the checkout. Set MODEL to the path to the approved Inkling 2 Mini checkpoint. Use an empty output path (move the existing observed directory aside in the disposable checkout). Follow the prior stream-acquisition rules. From this directory with shell pipefail enabled,

~~~sh
source setup.sh
bash lock.sh |cmp - LOCK.sha256
python3 -B ../phase_fourth/provider.py |nice -n 10 python3 -B measure_center.py --pipe
python3 -B judge_center.py >new.json
~~~

Alternatively run only the provider command on the source host, preserving the binary pipe. The measurement reads the pinned numerical adapter files. Compare all capacity, histogram, source, ordinary-merge and strip-index values independent of timing and resident memory. Compute tables from the newly produced verdict in the disposable checkout. The three runs share one source transfer. All training and deployment model inputs are absent.

The independent reference uses binary16 unpacking followed by bit-level BF16 conversion with ties to even. Nonfinite words are singleton intervals in all three implementations, and never admissible model inputs. No decision about preserving an arbitrary NaN payload enters the test. A generated alphabet test originally counted an inverse list once per distinct group, while encoding it once per **occurrence**. The test now computes the product with the original multiplicities. This check failed and was corrected before measuring any new Inkling state.
