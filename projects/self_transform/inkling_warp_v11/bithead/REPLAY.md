# Reproduce the 64-way development comparison

Use an empty scratch folder. Run the CPU reference on Linux with the same [versions and six-thread environment](../duel/REPLAY.md). The 282 checkpoint shards are supplied separately. No device or user-facing service is changed. The token file must match the pinned text model. The source loader downloads the [pinned public CLINC release](SOURCE.md) and saves only its in-scope training and validation portions. You can supply the same two files offline.

~~~sh
export STUDY=/absolute/path/to/gamma/projects/self_transform
export MODEL=/absolute/path/to/inkling-2-mini-text-bf16-af32
src="$STUDY/inkling_warp_v11/bithead"
mkdir first && cd first
bash "$src/stage.sh"
python3 -B source.py corpus
bash start.sh
cmp runs/predictions.jsonl "$src/runs/predictions.jsonl"
cmp verdict.json "$src/verdict.json"
~~~

The separately authored scorer is independent of the training stack. It checks all labels and indices, scores 24 arms and compares the same six FP32 fits and two packed controls against BF01. The original eight comparisons remain visible. The subsequent joint scorer uses a larger 16-comparison family. The two scorers do not choose or rank candidates for installation.

The [startup path](extract.py) uses exact shared-prefix batches, a warmed upstream model and the pinned message framing. The BF16 matrix resides in one tensor and only its sign bits change. The code calls a separate 64-row FP32 scoring view. A 32-byte digest of the active rows and one of the starting head identify the current state. The common list uses 64 single-byte token IDs. The alphabetical intent mapping is common to all arms. Panel indices, class names and split commitments are evaluation metadata. The decoder and its dependencies live in the [source lock](LOCK.sha256). Decoded masks and temporary activations are memory costs even though they do not persist for the lifetime of a specialist.

The independent inverse check covers the affected bytes twice per step. The Python implementation uses one 2,304-position int64 column index (18,432 bytes), one unpacked row (up to 2,304 bytes), an int16 XOR row (4,608 bytes), NumPy indexing temporaries and the packet. The precomputed SHA references cover component subsets. Building them uses temporary full-sized Boolean tables and immutable byte strings. They are verification data. The switching benchmark never supplies clean BF16 or original signs to the inverse. Inspect trace.jsonl for the reference construction, RSS, full tensor hash, replay times and external-equivalence checks. Resource accounting on another host should use new measurements, especially when the duration is below a millisecond.

For a replay without any checkpoint, run bash verify.sh here. Add WITH_TENSORS=1 for synthetic switching, optimizer, corruption and numerical tests.
