# Replay of seven fixed decoders

Run `bash verify.sh` with Python 3.10 or later in this directory of Gamma. The checker recounts all reported gates using the full-resolution records. It compares the ordinary binary16 weights to the previous [three-program trial](../native_library/README.md), the numerical inputs and compressed streams to the [lossless codec comparison](../factor_entropy/README.md) and all state transitions to their parents. The logged checks are reproducible from these files. Hashes alone cannot certify the numerical execution.

Use `WITH_TENSORS=1 bash verify.sh` for the independent unrestricted linear search, table construction and small tests, including generated data, a separate minimum-cost code search over individual blocks, the cast and corruption handling. This requires a C11 compiler with _Float16, little endian, Python 3.13 or later, NumPy and PyTorch. The [separate enumeration](RELAX_RESULT.md) describes the generator search.

## Full numerical replay

Provision the same checkpoint as in [the public replay](../peft_live/REPLAY.md). Use a private new OUT directory that does not already exist. At least 5 GiB must be available on the machine for the receiver. Only the pinned configurations and numerical tensors are fetched. Only the project code runs. No model prompt, generated action or external tool is involved. No raw factor or model arrays are written to disk.

    export MODEL=/path/to/inkling-2-mini-text-bf16-af32
    export OUT=/path/to/new-measurements
    set -euo pipefail
    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B -u run_bank.py --public-factors --out "$OUT"
    python3 -B grade_sizes.py "$OUT" >"$OUT/result.json"

Alternatively replace **only** the run_bank invocation with this pipe. The original run uses the same project.py code at the sending host, where MODEL is set.

    python3 -B ../native_gauge/project.py | nice -n 10 python3 -B -u run_bank.py --pipe --public-factors --out "$OUT"

Compare input.json's base list and numerical stream digest first. For each agreed state compare the ordinary and active site digests and the recovered adapter hashes. Different timings, peak RSS and machine identifiers are expected. If any source digest changes, stop. The implementation gives a single writer exclusive access during preflight and commit. It does not recover an interrupted write.

## Reading the records

The [original strip format](../native_library/FORMAT.md) defines the intervals, inverse ranks, active sets and framing. Only the losslessly coded numerical streams and message maps change here. [codes.py](codes.py) builds each table in decoder.json's order, using the [three- and six-pair codes](../phase_rate/README.md) and [the relaxed code](RELAX.md). The three lengths in each entry charge the reader map, offsets and choices respectively. Prefixes are fixed by code and index. There is no per-message choice among decoders.

Files are named by one-based method and zero-based transition. The active masks in order are 1, 3, 7, 6, 4, 0, 6, 2, 5, 0. The two visits to 6 and to 0 must agree byte for byte. Every nonzero state includes **all three** factor streams. The sum of strip distortion, reference rounding error, update energy and total error is taken over all projection entries before dividing. A site not affected by the chosen subset can still carry library data. Its movement is charged.
