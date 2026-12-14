# Recompute or recollect

Run **bash verify.sh** for the offline decision. Python, Bash and shasum suffice. It hashes the received measurements and comparison code, checks the frozen inputs and derives TABLES.md and verdict.json from the measured candidate lengths and the earlier numerical bank. The peer [block verifier](../phase_capacity/verify.sh) also reconstructs the parity bounds. For small exact examples run **WITH_TENSORS=1 bash verify.sh** with NumPy and a C11 compiler. That adds an independent reference encoder, corruption checks and numerical round trips. See test_codec.py for exact coverage.

A complete repeat needs compatible Python, PyTorch, NumPy, XZ support in Python, the same optional Zstandard executable and access to the three pinned public numerical releases. It does not use a language model. The numerical reader checks entire model files against the earlier receipts, restricts tensors to the expected shapes and orders, and verifies the source arrays bytewise, including the exact BF16 representation in C. No code from the public repositories is loaded. In a clean scratch copy with the adjacent inputs, choose a new absolute output path OUT and run

    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B -u experiment.py --public-factors "$OUT"
    python3 -B score.py "$OUT"

Compare all codes, sizes, compressed hashes and reconstructed source hashes in 1.json, 2.json and 6.json separately. Compression library versions matter. The generic methods are scored by actual output length. The arithmetic encoder runs a fixed grid of channel models. A four-byte method description and two four-byte lengths identify the selected channel pair. A fresh process reads the complete framed selection on stdin and writes decoded bytes on stdout. Neither original nor encoded tensors are published.

The C channel calculation is independent of the language-model runtime. Dimensions and factor order are shared decoder information from the original adapter classes. These are neither universal file sizes nor a full host memory budget. The reported comparison charges the earlier strip headers and origin ranks identically to both in-array strategies. The measured cleartext read time includes public retrieval. It should not be used for a resident switching claim.
