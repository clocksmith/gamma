# Replay

Run `bash verify.sh` in this directory. The standard-library verifier checks the input identities against the earlier public experiment, all candidate sizes, the deterministic selection rule and all accounting. It does not require the model.

To recover the compressed bytes from the numerical sources, provision the matching checkpoint as in the [public numerical run](../peft_live/REPLAY.md). With Python 3.13, PyTorch, NumPy, a C11 compiler and network access to the pinned public numerical files run

    MODEL=/path/to/inkling-2-mini-text-bf16-af32 REPLAY_SOURCE=1 bash verify.sh

The experiment uses one local CPU worker. A remote checkpoint reader can pipe the additional 24 original matrices from provider.py with --extra into qualify.py with --pipe using setup.sh on the receiving side. Only the program in this repository is executed. Wall time, memory use and dependency versions may differ. Keep all source tensors in memory. The [previous numerical experiment](../factor_entropy/REPLAY.md) provides the other three frames.
