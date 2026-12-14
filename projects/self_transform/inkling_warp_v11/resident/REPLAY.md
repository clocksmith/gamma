# Reconstruct the resident comparison

The raw inputs are the original weights on disk and three fixed endpoints of [the development LoRA study](../duel/REPLAY.md). See that page for the environment and how to set STUDY, CONTROL and MODEL. Run these commands from a new empty directory on a compatible CPU host with the checkpoint supplied separately.

~~~sh
src="$STUDY/inkling_warp_v11"
bash "$src/resident/stage.sh"
bash in_place/start.sh
for tag in A B C; do cmp "receipts/$tag.bin" "$src/resident/receipts/$tag.bin"; done
python3 -B score_stream.py receipts . retain.json |cmp - receipts/verdict.json
~~~

Compare the schedule, original factor, packet, reference and live state hashes, predictions and differences. New wall times, RSS, projection timings and host-specific numeric variations need separate records. The [switching plan](PLAN.md) was frozen before generating these receipts. Its scorer interprets binary margins only.

1. The first process constructs the integer state independently of the serving kernel. It reads the original shard spans directly and rebuilds all seven expected states. The live process receives one immutable packet per specialist, the digest table and the input metadata. It has no access path to the clean arrays of the reference process.
2. The second process reads the same source weights, narrows them to binary16 and simulates the arithmetic of an ordinary merged implementation. Each restored state has a separate canonical digest. The naively subtracted path measures drift against the canonical state for both currently active layers.
3. The third process loads the checkpoint once, verifies both aliases for each projection and replaces the two original projections. All subsequent preflights, edits, matrix reads, removal and audits use the same mutable code tensors. The 96-row FP32 tile is overwritten, then cleared. The preflight guarantees rejection before the first weight write on detected overflow under the tested single-writer model. It gives no process-crash recovery guarantee.
4. The independent scorer checks IDs, the order of all 300 forwards, every interleaved destination digest, all projection use counts and the closing sentinel. Timing receipts use monotonic CPU elapsed time in nanoseconds. Digest verification reads both live arrays and both scale vectors each time, without a full conversion or transfer. These are flat SHA-256 digests. The earlier GPU timings used a different method and tensor size.

For a local recount, run bash verify.sh in the committed directory. It verifies the trace and tables without a checkpoint or a model installation. Set WITH_TENSORS=1 for kernel, overflow, corruption and full-dimension arithmetic checks on generated inputs. Use the original host and checkpoint to reproduce actual state hashes and model scores.
