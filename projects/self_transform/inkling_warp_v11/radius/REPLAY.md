# How to check the comparison

The archived decision table can be reproduced offline with Python and shasum. From this directory run **bash verify.sh**. With NumPy and PyTorch installed, **WITH_TENSORS=1 bash verify.sh** adds independent scalar checks against the vectorized integer bounds. These include signed endpoints, a zero radius, known attainable gains, intermediate rounding and inversion. The recorded projection and factor hashes refer to the original full-model tests. The integer score comparison uses only Python fractions. The geometric means in the separate factor-coding diagnostic use ordinary floating point.

The offline count cannot authenticate the raw matrix products. To repeat them use the already provisioned checkpoint from the [full unmerged execution](../peft_live/REPLAY.md). Set MODEL to its absolute path and OUT to a new absolute path in private scratch. These commands read the nine numeric safetensors revisions into memory and verify each pin. The same public files were used for [the original coding experiment](../complex_budget/README.md). No remote code or answers are executed. Use a CPU and the numerical versions specified in the timing receipt for a byte-level comparison.

    export PYTHONPATH=.:../phase_response:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
    export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B -u measure.py --public-factors --out "$OUT"
    python3 -B judge.py "$OUT"

Alternatively supply twenty raw BF16 projection matrices on standard input, in layer order 4 through 23, with **--pipe**. The source host runs python3 -B matrix.py LAYER --pipe with MODEL set. Keep stderr separate. The receiver checks the Q16 code and row-step digests before each group, then the hash of every direct integer target against the prior full-adapter execution. The numerical fitter reuses the BC01 procedure with only its accepted layer range expanded. Older program digests must remain identical on the original three layers.

The scoring pass constructs a temporary direct merge as an oracle for the radius calculation. It deletes this array before any actual program is executed. A second measurement reconstructs each intended program and target in small tiles, computes the exact integer error and hashes both prospective outputs. The original updater separately preflights, applies and removes the program. This checks that every observed array equals the one scored in tiles. The inverse uses the live code array, its row steps, the packet and digest identities. The measurements also retain a float64 copy of the target update, which is inaccessible to the inverse. There is no claim of recovering the raw BF16 input.
