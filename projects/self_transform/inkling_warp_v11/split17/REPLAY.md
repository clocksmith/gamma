# Reproduce the split comparison

Use the [duel](../duel/REPLAY.md) and [query](../query17/REPLAY.md) CPU environments. Finish both original comparisons for binding-S2. From an empty working directory run

    export STUDY=/absolute/path/to/gamma/projects/self_transform
    export CONTROL=/absolute/path/to/the/output/controls
    export QUERY=/absolute/path/to/the/query/run
    export MODEL=/absolute/path/to/inkling-2-mini-text-bf16-af32
    src="$STUDY/inkling_warp_v11/split17"
    bash "$src/stage.sh"
    bash split/start.sh

The launcher verifies the query and output controls, fitting gradients, reference endpoint and source files before evaluating the new fit. It never reads the independent cases. The query projection stays in the previous reference precision while the two attention outputs share the same Q16 starting points as the prior experiments. The new adapters are unmerged FP32 low-rank factors throughout. The final equality of weight digests checks that the references were intact. It is not a measurement of inverse editing.

Use bash verify.sh in this directory to repeat the model-free decision calculation and the local diagnostic aggregation using the committed controls. WITH_TENSORS=1 bash verify.sh additionally runs the graph tests with PyTorch. The local derivative uses the original head direction and query change at one invocation. The counterfactual distribution holds the original keys, bias, sink and mask fixed. The full model scores separately include all changes to later computation.

## Reading the turnover

For a pair with signed margins p and n, define the mean c = (p+n)/2 and half-gap h = (p−n)/2. At a threshold of zero the pair is complete exactly when −h < c ≤ h. A common shift can change both answers without helping the order. The auxiliary turnover table partitions changes from the unedited run into squared movement in c and h. It also counts complete pairs at the most generous common threshold, selected with the answers known. This is a descriptive bound only. It cannot replace the prespecified score at zero or the training requirement.
