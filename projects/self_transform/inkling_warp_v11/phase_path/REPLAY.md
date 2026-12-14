# Reproducing PT01

From this directory, **bash verify.sh** with Python 3.10 or later checks identities and recomputes the public-factor gate. With a C11 compiler and NumPy, **WITH_PATHS=1 bash verify.sh** adds independent rational evaluation, optimal path replay and a second search on a fixed subset. **WITH_TENSORS=1 bash verify.sh** also runs PyTorch tests, including numerical gradient checks and a true-sized packet over generated data. Only a private temporary library is compiled.

## Synthetic training

Copy this directory and its siblings into private scratch, excluding the learned and measured directories. No model weights or activations are needed to reproduce the seven functions.

    nice -n 10 bash train.sh
    python3 -B pt_tables.py train

The source of the equal mixture of Gaussian and Laplace vectors is the PCG64 generator initialized to 121474 for each run. Each update presents the same 160 sequences of 32 pairs to the three rates. The script uses a fresh draw at every update. The first word of a sequence sees state zero. After a Viterbi pass the optimizer differentiates the log of the mean squared error at each rate with respect to the shared parameters, averaging the three log errors. It holds the chosen edge sequence fixed and treats rounding as identity on the backward pass. The actual integer emissions determine the forward loss. Use a second seed, 8085731, only after all seven endpoints have been written. Run pt_check.py learned to recompute the six test cells per method. The independent NumPy predecessor search uses the first twelve rows of every cell. It compares entire paths and costs. The C implementation searches the entire set once more and the independent scorer checks every emission.

## Repeating deployment on public updates

Use the original learned directory and both parameter and software digests for byte-level comparison to the stored deployments. Set MODEL to the [common checkpoint](../peft_live/REPLAY.md). With a clean absolute output folder name in OUT run the following in Bash. The output directory must not already exist.

    export PYTHONPATH=.:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
    source setup.sh
    bash public_lock.sh |cmp - PUBLIC.sha256
    nice -n 10 python3 -B -u pt_public.py --public-factors --out "$OUT"
    python3 -B pt_grade.py "$OUT"

The optional --pipe argument expects the raw BF16 bytes of the three projections in order 11, 17 and 23 from the earlier [reader](../complex_budget/matrix.py). It allows a separate checkpoint host. All public sources are data-only, checked on input and never executed. The scoring code reconstructs the full published change and checks its squared norm against [earlier independently measured spectra](../peft_live/SPECTRA.md). The scalar summary alone does not validate a source matrix or its forward effects. Repeating the full experiment is required to check those bytes. No packet containing third-party factors is published.

## Packet and workspace

Each PT01 program contains a 32-byte header, 28 six-byte descriptors with zero padding, 24 signed head coefficients, up to 21,504 coefficient bytes with zero padding and a 32-byte checksum. Identity includes the original Q16 state, the ordinary 18,356-byte alphabet and the selected extra parameter bytes. An input bound to the wrong family, state or dictionary is rejected. This is a checksum for an honest replay. It is not authentication. The program does not record a weight backup. One writer controls all steps. Installation and removal each decode their factors once from bytes and perform separate read-only preflight and write passes. Neither pass changes scales. The checks restore the initial Q16 row lattice. They do not recover the original BF16 encoding.

One rate-b trellis term for a length-n vector uses n·b bits. No state is carried across vectors, although states can cross adjacent heads within a vector. A trial orientation common to all heads supplies a heuristic proposal. Once the combination is chosen the solver finds the path over the whole rotated vector again. The proposal is not a proof that a combination of individually chosen head angles is optimal.

At width 3,072 the C path optimizer uses a 16,384-byte local array of scaled coordinates, 256 bytes of state costs and up to 49,152 bytes of predecessor indices. It is used only while fitting. This excludes NumPy inputs, outputs and calling overhead. The ordinary shared tables remain necessary for fallback coefficients. A decoded PT01 table has 1,344 pairs occupying 5,376 bytes at 16 bits or 21,504 bytes in this binary64 evaluator. Shared index permutations, signs, lookup arrays and binding data also occupy working memory. The measurement process holds the full teacher update, SVD factors, candidates and comparison temporaries. Each actual deployment reconstructs both factors in binary64 and uses 64-row tiles, including a 1,572,864-byte field tile before further scratch. These deployment costs are distinct from the 21,760 stored bytes per matrix. This CPU reference is neither a GPU implementation nor a general proof of cross-platform rounding of floating-point matrix products.
