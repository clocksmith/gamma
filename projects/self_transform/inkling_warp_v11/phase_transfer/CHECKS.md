# Reproduction

See the [corrected citation and staging note](CORRECTION.md) and [frozen source description](SOURCE.md). No release includes utterance strings or source user names. Prediction rows use the frozen permutation of zero-based public data row indices. For scoring we also keep the integer destination and the first-occurrence index of the contributor within the assessment part. The latter permits repeated-measure calculations. The digest covers every triple in order. Public indices allow linkage back to the public data.

**Without model access** use `bash verify.sh` from this directory. The checker rebuilds the eligibility evidence, the condition on the earlier replay and the scores. It checks prediction digests from both repetitions, frozen choices and packet integrity, control tokens, transition and timing receipts, contributor totals, adjusted tests, the bootstrap sample and all confusion counts. Supply the original CSV using `PUBLIC_SOURCE=/path/to/public.csv` to reconstruct the anonymous scoring triples directly. The switch receipts alone cannot establish that an independent model execution would have the same outputs. `WITH_TENSORS=1 bash verify.sh` adds generated numerical tests with PyTorch. The compiled AVX timing paths also run on the actual execution host.

**With the model** use the six-thread CPU host specification and [checkpoint](../duel/REPLAY.md) from the development comparison. Start in a new empty folder on a CPU supporting AVX2 and AVX512F, BW and DQ. Use the matching Python packages, GCC, a C11 compiler, shasum and sha256sum. The full model stays on CPU. No public adapter is required to reproduce this separate head-training experiment. Keep other panels closed.

~~~sh
set -euo pipefail
export STUDY=/absolute/path/to/gamma/projects/self_transform
export MODEL=/absolute/path/to/inkling-2-mini-text-bf16-af32
src="$STUDY/inkling_warp_v11/phase_transfer"
bash "$src/stage.sh"
cp /path/to/public.csv home.csv
python3 -B draw.py home.csv | cmp - PANEL.json
bash household/start.sh
python3 -B "$src/score_keys.py" home.csv | cmp - "$src/labels.json"
for f in runs/*.bin runs/{predictions,controls}.jsonl;do cmp "$f" "$src/$f";done
python3 -B judge.py . home.csv | cmp - verdict.json
~~~

The original evaluation driver receives no assessment labels. The scorer recreates them from the pinned public source in a separate process. Compare the output head hashes, retained choices, paired test results, score digests and the packet files. Clocks, resident memory, which timed implementation wins calibration, and hashes of files containing those quantities may change. Report differences even if accuracy agrees. No rerun can make the same requests fresh again.
