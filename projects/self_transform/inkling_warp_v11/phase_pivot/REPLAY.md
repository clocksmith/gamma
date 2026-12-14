# Replay of the rank-plane comparison

Use **bash verify.sh** in this directory with Python 3.11 or later to check the source and numerical receipts, compare all archived spectral weights and factor identities, verify the timing and common search counts, and reproduce the verdict and tables. The replay cannot recompute the original projections or verify their numerical content without the original ingredients. With CPU PyTorch, NumPy and a C11 compiler, **WITH_TENSORS=1 bash verify.sh** adds generated small tests and an end-to-end generated projection.

## Acquisition

Provision the pinned private model as in [the earlier experiment](../peft_live/REPLAY.md). Never execute any code from the numerical model files. Copy this directory adjacent to the original and keep the siblings. Remove outputs from the new copy only. In a fresh Bash shell run

    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B test_pivot.py
    nice -n 10 python3 -B full_fixture.py
    nice -n 10 python3 -B measure_pivot.py --public-factors
    python3 -B audit_pivot.py > verdict.json
    python3 -B tables_pivot.py > TABLES.md

The measurement downloads the nine pinned numerical files into memory. The acquisition path and all parsing are bound to the original roster. With a separate checkpoint host stream the raw BF16 output projections in the order 8, 14, 20 using provider.py on that host and append **--pipe** to measure_pivot.py. In this mode read_s includes waiting for the bytes. Both source and computed grid digests must match the prior measurements. Output files are created exclusively. Reproducing byte-level outcomes requires the same floating point behavior, including product order, SVD signs, NumPy math implementations and near-tie rounding. This is a single-writer CPU reference.

## Encodings and verification

Use [the coefficient path decoder](../phase_path/REPLAY.md) and the two fixed-rate [BC01 programs](../complex_budget/REPLAY.md). Setup restricts the site checks of the two prior headers to the three positions for this test. It changes no numerical rule in either file. The disposable module copies and compiled C library live in a private temporary directory. The 21,760-byte program includes angles for the attention heads in the path methods, precision data, actual scales, all framing and padding, and binding to the grid and the static parameters. A rank-plane rotation chosen during fitting has no extra field. The static alphabet for path alternatives takes 18,356 bytes. Free uses another 5,376 bytes, Twist 432. All six longer fits use Free. Count working copies separately. Expanded factors take 43,008 bytes per active term at FP64. The full teacher and verification temporaries are outside this number.

For each program a separate calculation walks all 7,077,888 positions of the decoded field. It uses a different summation via an explicit Einstein contraction and constructs the expected active hash without saving the starting matrix. It also checks the unrounded decoded loss and the nearest-grid error. Within 1e−8 of a tie in step units, verify agreement to 1e−8 with the declared binary64 product and use that product for tie resolution. The tables give counts of such positions. Neither this comparison nor a repeat on the same hardware proves cross-platform arithmetic identity. No teacher parameters are published. A full rerun requires new network access to the exact revisions.

The first full-size synthetic fixture failed at its initial hash before any numerical experiment. The tensor-to-NumPy conversion in the digest function could not convert a BF16 tensor. The corrected fixture hashes a uint16 view of the generated BF16 bits and passes its generated factors as exact float32 expansions, as in the numerical loader. All ten methods then passed 20 generated round trips on a 2,304 by 3,072 array. We refreshed the fixture pin before the first retrieval for this comparison. No fitter, site, input, code or criterion changed.
