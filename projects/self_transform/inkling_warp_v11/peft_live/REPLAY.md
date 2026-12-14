# Replay the numerical adapter comparison

Run **bash verify.sh** in this directory. It checks the pinned manifests, the separate spectral measurements, full arithmetic and token receipts, and reprints both tables without a checkpoint or network connection. With PyTorch and NumPy installed, **WITH_TENSORS=1 bash verify.sh** also runs the mutation, rollback, shape and malformed-input tests. Receipts attest observations. Replay of the scorer cannot alone authenticate the original model.

To repeat inference use a new empty work directory, the existing checkpoint and the CPU dependencies in the [training replay](../duel/REPLAY.md). The reader streams nine SHA-256 pinned public data files and their configurations. It does not import third-party repository code. The normal run does not save factor files. Set STUDY to the absolute path of projects/self_transform and MODEL to the directory containing the pinned manifest and shards.

~~~sh
src="$STUDY/inkling_warp_v11/peft_live"
bash "$src/stage.sh"
bash packet/start.sh --public-factors
python3 -B peft_score.py receipts . retain.json |cmp - receipts/verdict.json
~~~

Run timings, memory, transfer retries, BLAS differences and CPU-specific output digests may vary on another system. Recompute the verdict, compare the full lists of changed requests and record any differences. The registered test rejects an inverse that changes the local starting bytes or the final replay on the same host. It uses one resident model for the entire admitted roster.

To repeat the independent spectrum measurement, use a clean checkout with the same header inventory, an empty output directory, one math thread and the command-line arguments in [the spectrum reader](spectrum.py). The separate reader never needs the base checkpoint. See the [rectangular matrix correction](FIX.md) for the issue found before inference.
