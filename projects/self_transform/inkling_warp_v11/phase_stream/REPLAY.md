# Independent checks and numerical replay

The [prospective study](PLAN.md) depends on the [generated selection](../phase_channel/README.md) and the [actual short-interval placements](../phase_fleet/README.md). `FIXED.sha256` predates the generated fit. `LOCK.sha256` also binds the winner, expected timing from generated inputs and the full input receipts. The long run uses a single worker. All complete projections are converted once from an unmodified text checkpoint. The measurement concerns their numerical representation alone.

1. Run `bash verify.sh` here to check pins, reconstruct the exact allocations and path lengths, independently recompute the lower and upper allowances, audit numerical comparisons and repeat the tabulation. The verifier cannot recover the 144 physical digests from clock and count data alone. The high-water calculation adds the parent and reader maxima.
2. Use `WITH_TENSORS=1 bash verify.sh` for the generated forward and recovery tests. The original environment uses Python 3.13, NumPy and PyTorch plus a C11 compiler with _Float16 on a little-endian host.
3. Provision the pinned checkpoint as in the [CPU study](../peft_live/REPLAY.md). From this directory prepare a new copy without results to reproduce the calculation. The program requests only public numerical weights and validates their hashes. The example below is for locally provisioned weights.

~~~sh
set -euo pipefail
original=$PWD
target=$(mktemp -d ../wide.XXXXXX)
cp *.py *.c *.sh *.sha256 PLAN.md decoder.bin projected.json "$target/"
cd "$target"
export MODEL=/path/to/inkling-2-mini-text-bf16-af32
bash run.sh
python3 -B tables_stream.py >TABLES.md
python3 -B compare_stream.py "$original/archive" archive
~~~

In the original run a separate CPU with the same checkpoint supplied `../phase_fourth/provider.py` by pipe to `bash run.sh --pipe`. All input and active digests must agree. A new Python process called by the writer receives the active words through its standard input. It can read the fixed 50-byte decoder, not the starting arrays or a copy of the numerical library. The caller stores the library at the base boundary. For an active destination it disposes of the previous temporary program and the index after the in-place commit. Subsequent recovery uses a new reader process each time. Sessions use a single writer. This does not implement crash recovery.

The dynamic path objective counts changed words. Squared errors use the assigned representatives with the same deterministic ties in every run. The deployment includes all five preflight comparisons and simulated costs. A deployment built to minimize switch latency could differ. Its performance would require measurement.
