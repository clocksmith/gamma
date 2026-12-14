# Replay whole-adapter recovery

From this directory, **bash verify.sh** checks the numerical receipts without the model. The standard-library counter takes the size of each preimage from the published [site histograms](measured/projections.json), forms the exact integer product, computes each group's capacity and checks the ranks, accounting, all starting, active and final digests and timing totals. This confirms consistency of the observations. It cannot verify a hidden weight value or re-execute a kernel without the original model.

**WITH_TENSORS=1 bash verify.sh** adds exhaustive round trips for all signed and unsigned program states at ranks two through five, dyadic shifts at rank two and sampled higher-rank layouts. Tests include a real native numerical writer on small generated arrays and deliberate capacity, integrity and side-index faults. Set up a C11 compiler with _Float16, NumPy, and PyTorch.

For a complete repeat, follow the [pinned public-data setup](../peft_live/REPLAY.md) on an authorized CPU host. Use the raw checkpoint directory MODEL and an unused private directory OUT. With a single writer and no other process accessing its buffers, use Bash.

    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B -u experiment.py --public-factors --out "$OUT"
    python3 -B recap.py "$OUT" > "$OUT/../regenerated.json"

Alternatively add --pipe and supply stdout of **python3 -B project.py** on a provisioned host as the sole input. This is how the recorded run read the arrays. Files from the public model hub are configuration and numerical data only. Verify their original revisions and digests before processing them. No adapter, projection value, per-cell preimage list or full recovery index is saved to disk.

## Allocation and arithmetic

Keep 120 native binary16 projections and 120 pairs of ordinary BF16 factor arrays simultaneously. The model contains many other parameters, which this experiment never needs. At ingest, reproduce the [previous scale and Q16 digests](../peft_live/receipts/start.json) without using them for any later inverse. Convert directly from BF16. Compile one factorization at a time, discarding the original orientation before installation. Check every normal sum against the published rank order. A difference retires the order-preservation claim. The identity for a quarter turn concerns real products. Changes to evaluation order can affect floating-point results. Directly re-evaluate the product in both orders while installed as a separate audit.

The BF16 factor arrays here require 34,996,224 bytes in total. Each site also needs its shape and rank. Absolute current magnitudes and the first input sign bit determine the codeword. In the dyadic arm, normal exponent bounds determine a unique center for each rank. Use the same shift with opposite sign on the other factor. Reject a subnormal, a zero axis, or an insufficient range. The initial state in each arm is a compiled packet. The dyadic one uses its own centered initial state. Recovery of the raw publisher orientation would require more information.

The active tensors and each factor pair have SHA-256 digests. The writer checks two digests per site at each boundary, 7,680 bytes per such list in binary, larger as JSON. The model and program hashes are integrity conditions only. We do not brute-force candidates using digests. Keep the method and canonical decoder fixed. Only the external arm retains a separate rank between calls. The other arms can read it out of the actual rank factors. The representation itself is therefore carrying information about the original checkpoint. It would be misleading to describe the recovery information as nonexistent.

All paths reconstruct products in tiles of at most 64 by 3,072 entries. Each binary64 tile is at most 1,572,864 bytes. A native word tile is at most 393,216 bytes. The source alphabet requires 17,408 bytes. Each reconstructed FP32 factor pair uses at most 688,128 bytes. One-projection temporary factor views, interval arrays, magnitude checks, sorting, unwritten candidate tiles, Python integers, environment, checkpoint conversion and acquisition add to peak memory. Program operations use no complete projected matrix as workspace. The model projection stream may be much larger than the workspace. [Times and process RSS](TABLES.md) count actual expenses. No reported numbers refer to generation throughput or to production GPU inference.

Canonical factors are used to reconstruct the ordinary displacement on undo. To repeat the rank comparison, check every entry using the named canonical digest and compare costs with and without external storage. A service needing simultaneous readers, concurrent writers, rank-order-dependent unmerged floating-point outputs or interrupted-write recovery requires a different contract.
