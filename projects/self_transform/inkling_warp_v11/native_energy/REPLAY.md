# Independent checks

From this directory run **bash verify.sh**. This checks all manifests, compares the prior control hashes and recomputes every cost comparison. The standard library counter reads the per-site metadata and all 42 compressed lists. It uses the recorded ordinary preimage multiplicities and bin populations, without addresses, selected assignments or source digits. It separately computes the coefficient count at the threshold and one below. No assumption on the distribution of ranks is needed. A reviewer can check those combinatorial results without Inkling.

The counter works in the reverse group order from the writer. At an exponent, each exchange consumes one unit and remaining exponents all cost multiples of four. For a remaining budget b, after j exchanges the next group has floor((b−j)/4) units. Bins at the current cost contribute a polynomial product. The verifier packs its coefficients in one integer, with 24d+1 bits per coefficient up to degree d, since at most 3,072^(2d) ordered position lists are available. It separately uses the binomial formula for fixed disjoint pairs. Repeating **WITH_TENSORS=1 bash verify.sh** adds exhaustive small cases, malformed encodings, ranks beyond 64 bits, native arithmetic and inverse tests. Use a C11 compiler with _Float16 support, Python 3.11+, NumPy and PyTorch.

## Independent repetition with real data

Use the provisioned [Inkling CPU checkpoint and adapter configuration](../peft_live/REPLAY.md). The preimage scanner, original controls and mutation procedure are taken directly from [native_phase](../native_phase/REPLAY.md). Pin the authorized source data, set MODEL to the model directory and OUT to a new private output directory outside the checkout. With network access to the pinned numerical files only, from this directory run

    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B -u collect.py --public-factors --out "$OUT"
    python3 -B count_again.py "$OUT" > "$OUT/../verified.json"

Alternatively pipe stdout from **python3 -B stream.py** on the model host to collect.py and add --pipe. The stream checks the model manifest. On receipt the test also reproduces the actual scale and code hashes of [the previous two-site substrates](../peft_live/receipts/start.json). Earlier native output hashes must agree. Every factor file is revision- and SHA-pinned before interpretation. No model repository code is used. No public weights are written. All timings and RSS depend on the environment and the digest of each row list is computed on its uncompressed bytes.

All eight methods use the same original byte arrays, preflight and verified writer. The active state and the immutable factor identity are checked before and after a call. Wait for each reversal before invoking a new operation. Do not share this writer with other threads or processes. The source SHA verifies restoration, and the preflight reference protects installations against a different numerical result. Neither is an inverse map. No proof of recovery if interrupted during writing. Capacity failures invalidate an arm for cohort comparisons. No carryover of data from fresh answers, blind panels or evaluation-only inputs. Only direct numerical comparisons are admissible.
