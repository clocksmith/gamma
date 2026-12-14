# Reproducing the live projection test

In a full Gamma checkout run `bash verify.sh` here. The startup hashes, choice of alternative encoder, body size checks and final scores are independent of generated prose or the network. Two separate reference studies supply the required numerical and transcript digests. This command restages the same inputs in a temporary directory, runs generated decision tests and rebuilds the verdict and tables from stored predictions. The manifest hashes and numerical records are required. Recomputing the activations or observing in-place memory requires the checkpoint. For a generated two-site test with a separate decoder, a corrupt last strip and exact export, use `WITH_TENSORS=1 bash verify.sh`.

## Full CPU rerun

Use Linux x86-64 with a single reserved six-thread slot, Python 3.14, PyTorch, NumPy, tokenizers, gcc with _Float16 support, more than 55 GiB available and at least 4 GiB free in the shared-memory file system. The original execution is sequential, with all GPU paths disabled. The required model revision is the [same checkpoint as the adapter comparison](../peft_live/REPLAY.md). Set the two absolute paths first. Start from a private empty directory.

    export STUDY=/path/to/gamma/projects/self_transform
    export MODEL=/path/to/inkling-2-mini-text-bf16-af32
    src=$STUDY/inkling_warp_v11
    bash "$src/native_live/stage.sh"
    bash active/start.sh --smoke
    bash active/start.sh --public-factors
    python3 -B live_grade.py observed "$src/native_joint/measured" |cmp - observed/verdict.json
    PYTHONPATH=. python3 -B "$src/native_live/live_tables.py" observed "$src/native_joint/measured"

The public switch permits one fetch of pinned adapter configuration and tensor data. No upstream executable file, command in a prompt, or model response is run. Fail closed on receipt or build mismatch. The decoder starts with only the enrolled format, the active projection buffer, program identifiers and shape information. It must independently recover the original bytes without reading the model files or reacquiring the factors. Confirm the 120 digests in each arm against eligible.json, the returned factor digests and both final logit hashes. Compare decisions by history ID and factual index, including errors. Costs and resident memory depend on the machine. Reversibility has no tolerance.

Greedy path matching scores the complete expected command until the first disagreement. A later teacher-forced match does not revive a failed command. Starting a plain text answer is the entire stopping criterion. No judgment of the resulting text is possible here. This regression exercise uses fixed, public histories and a strong deterministic decision rule.
