# Checking ordinary output rows carrying both a program and their starting state

`bash verify.sh` compares source and receipt digests, rechecks the 28 fitting choices against the locks, confirms identity of the six feature batches at the split level and the individual block digests across the three studies, and rescores all 34 arms from the request indices. It reads the individual predictions, serving receipts and 100 switch records without the training runtime. It does not reproduce a model execution. `WITH_TENSORS=1 bash verify.sh` additionally compiles the decoder and runs the generated numerical tests. The latter requires a C11 compiler, PyTorch and NumPy.

Use a new empty scratch directory to repeat the actual model run. Follow the [six-thread CPU reference](../duel/REPLAY.md) with the pinned 282-shard checkpoint and matching tokenizer. Include the same [earlier data](../bithead/SOURCE.md) and measurement files at their checked-in paths. Keep the official test split and the other sealed panels closed.

~~~sh
set -euo pipefail
export STUDY=/absolute/path/to/gamma/projects/self_transform
export MODEL=/absolute/path/to/inkling-2-mini-text-bf16-af32
src="$STUDY/inkling_warp_v11/phase_head"
mkdir native-check && cd native-check
bash "$src/stage.sh"
python3 -B source.py corpus
cp "$src"/{REPEAT.sha256,LOGGER.md,DERIVED.sha256,repeat.sh} .
bash repeat.sh
cmp runs/predictions.jsonl "$src/runs/predictions.jsonl"
for f in runs/*.bin;do cmp "$f" "$src/$f";done
~~~

Compare all accuracy counts, feature and weight hashes and recovered programs. The timings, memory and traces containing them will differ. Every native program has 64 rows with 288 bytes per row plus a 64-byte header. The 64 common token IDs, alphabetic intent mapping, numerical lookup tables and training scratch do not disappear when timing. The external comparison uses the same released readout task and has no rollback requirement. Native and decoded weight copies have identical scores on the same features. Removing tiny values from Triple is a distinct sparse comparison. All serve and replay checks compare numerical observables on the archived development requests. This study cannot attribute held-out task gains to post-training self-modification.

The original driver logs the last prediction-loop name in the final arm field. [The corrected replay](LOGGER.md) changes only this log assignment. To observe the original failure, use another empty directory and run `bash pt/start.sh` instead of `bash repeat.sh`. It finishes inference then stops with the recorded scoring error. The original failure record replaces the local working directory with a dot. Both output trees and the code for both scorers are provided. The agreement check permits differing clock and high-water fields and verifies hashes of their respective files separately.
