# Repeating the finite search

From here run **bash verify.sh** for offline integrity and all aggregate comparisons with standard Python. With NumPy and a C11 compiler, **WITH_TENSORS=1 bash verify.sh** additionally compares the optimized C search with literal exhaustive evaluation on generated cells, including the sign asymmetry of the int16 endpoints and different zero cases. Neither aggregate replay nor the generated tests by themselves authenticate the public matrices.

For the full comparison set MODEL to the [already provisioned checkpoint](../peft_live/REPLAY.md) and OUT to a new absolute private scratch path. From this directory run in Bash with PyTorch, NumPy and a C11 compiler.

    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    python3 -B test_cells.py
    nice -n 10 python3 -B -u run_finite.py --public-factors --out "$OUT"
    python3 -B fc_judge.py "$OUT" |cmp - verdict.json

If the checkpoint is on another machine, pass --pipe to run_finite.py and pipe the thirteen starting matrices from ../radius/matrix.py LAYER --pipe in ascending order 4, 6, 7, 8, 9, 10, 13, 14, 16, 18, 19, 20, 22. Use only stdout for the binary stream. The measurement rechecks the model and all four public identities and requires byte equality of every direct integer target with the prior full public merge. It runs one process in a single writer setting on the local Mac. No inference, server changes or new prompts are involved.

The independent array implementation builds each proposed deployment in 64-row tiles before either installation. It checks every row loss, computes the digest of the intended codes and scales, and separately exhausts every tangent and all right-angle choices at six locations per matrix. These positions include the ends of the array, largest and smallest starting norms, and largest intended displacement. Resolve duplicate positions by the deterministic order in literal.py. The recorded visit count is actual candidate evaluations, including probes at the vertex and any repeated endpoint. It excludes pruning tests and identity initialization.

The C writer sees the current state and the fixed instruction arrays. Each accepted mutation uses a separate read-only feasibility pass. The SHA-256 state checks occur before and after. The original input buffer and the separate target are discarded before application. The inverse decodes from the same program and recomputes the signed rounded terms. As in the earlier experiments, rollback is to the row-quantized representation. The software assumes validated numerical files and an uninterrupted exclusive writer. It is not a concurrent crash recovery system.
