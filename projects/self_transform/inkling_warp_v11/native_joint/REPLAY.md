# Reproducing the projection and adapter round trip

Run **bash verify.sh** in this directory for a standard-library replay. This checks the file manifests, reselects coefficients from all 288 generated-data cost records, compares every identity digest with a separate [ordinary merge](../native_gauge/measured/projections.json), and recomputes agreement, storage totals, time distributions and all comparison gates. A digest check establishes consistency. A full numerical replay requires the model and adapter.

**WITH_TENSORS=1 bash verify.sh** adds small exhaustive dynamic-programming tests, a full finite-cast check, interval endpoints, generated integrity failures and four independent returns on a synthetic 1,024 by 2,304 matrix. Requirements include Python 3.13 or later with NumPy and PyTorch, zlib and a C11 compiler with _Float16 support. No code is executed from the model repository. Use a little-endian machine, a single writer and at least 14,155,776 free bytes of shared memory. Do not share the in-progress state with model users.

## Fit before loading the model

Use new empty output paths. The generated seed stream, rates, schedule and objective are fixed in [the fit protocol](TRAIN.md). The original search was run once on one low-priority CPU thread. The learned coefficients, all choices and a separate diagnostic are recorded under learned/.

    source setup.sh
    bash path_lock.sh |cmp - PATHS.sha256
    nice -n 10 python3 -B -u fit_paths.py --out "$LEARN"
    cmp learned/generators.bin "$LEARN/generators.bin"

Wall times vary. Across libraries require exact selected generator bytes before using any comparison. The complete table costs 96 shared bytes, 32 for any one trellis. The schema, fixed low-bit mapping, DEFLATE implementation and software are additional shared dependencies. No per-specialist training is done during numerical replay.

## Measurement

Point MODEL to the licensed provisioned checkpoint as in the [public-adapter replay](../peft_live/REPLAY.md). Select an unused path OUT. The reader may be on a separate machine with the same trusted code. Only raw projection bytes flow down the pipe. The writer reads the pinned public AntiLoop configuration and adapter once using the strict data reader. The script receives no task prompts or labels.

    set -o pipefail
    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    pin=$(shasum -a 256 learned/generators.bin |cut -d " " -f1)
    python3 -B ../native_gauge/project.py |nice -n 10 python3 -u -B trial.py --pin "$pin" --public-factors --out "$OUT"
    python3 -B joint_grade.py "$OUT"

One shared segment is reused for the 120 sites. Its largest view has 7,077,888 words. BF16 source enters this array directly and conversion proceeds by 64-row strips. Unused space is cleared before the next matrix. No full original tensor or full delta array is available to the inverse. We initially receive the complete factor release in the writer. At the start of each site the corresponding two arrays are moved to a byte stream and zeroed. At the end of an accepted installation the local stream is discarded. The separate reader process gets the site number, the live shared array and the fixed decoder. It exports the exact original factor bytes, which serve as input for the next method. It has no expected starting projection, prior adapter stream or per-site recovery index. This is a data-dependency test, not secure memory erasure.

## Resource boundary

The 112 bytes per strip include identity fields, length, adapter SHA-256, starting strip SHA-256 and integrity SHA-256. They occupy actual projection bits. They are additional to the compressed factors and the variable-length preimage index. During conversion, preflight and recovery there are temporary floating-point products, strip copies, compressed bytes, preimage ranks and path backpointers. In particular the largest binary traceback uses 262,144 bytes per solve. One decoded site can have up to 344,064 raw BF16 bytes, and its expanded FP32 factors occupy twice that. The full original file headers and off-line publication remain necessary for independent replay. They are not outputs of the inverse. The per-projection schema specifies how to reconstruct A and B from the exported bytes.

Memory figures are sums of process high-water marks, double counting the shared segment, with a separate writer-only figure. The source stream process, the transport and the rest of a model are excluded. Total elapsed includes retrieval, conversion, reference checks, the reader startup and all method runs, stopping before the final JSON summary. The tables report the extra time for interprocess transfer and synchronization. Timing a projection is not timing a model switch.

See the [falsifiers](PLAN.md), [finite representation](FORMAT.md) and [pinned implementation](LOCK.sha256).
