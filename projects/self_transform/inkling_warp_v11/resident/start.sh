#!/bin/bash
set -euo pipefail
: "${CONTROL:?directory of the two-site comparison}"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-resident pairs_input_spec=panels.json,schedule.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=panels.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c TRAIN.sha256
source prepare.sh
cmp TRAIN.sha256 "$CONTROL/LOCK.sha256"
python3 -B schedule.py |cmp - schedule.json
python3 -B batches.py "$MODEL/tokenizer.json" |cmp - layout.json
python3 -B score_duel.py manifest.json "$CONTROL/fits.jsonl" "$CONTROL/results.jsonl" |cmp - "$CONTROL/verdict.json"
mkdir reference receipts
for group in binding-S1 binding-S2 binding-S4;do
    python3 -B -c 'from pathlib import Path
import check_control,sys,json
print(json.dumps(check_control.check(sys.argv[1],Path(sys.argv[2])/"runs"),indent=2,allow_nan=False))' "$group" "$CONTROL" |cmp - "$CONTROL/runs/$group.receipt.json"
    mkdir "reference/$group"
    cp "$CONTROL/runs/$group"/{locked.json,svd_lora.f32} "reference/$group/"
done
gcc -O3 -std=c11 -march=native -Wall -Werror -fopenmp -fPIC -shared tile.c -o tile.so
LIB=./tile.so python3 -B test_resident.py
echo "pins" "$(date -u)"
nice -n 10 timeout 10m python3 -B pins.py >receipts/pins.json
echo "half" "$(date -u)"
nice -n 10 timeout 10m python3 -B half_replay.py >receipts/half.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
echo "resident" "$(date -u)"
nice -n 10 timeout 60m python3 -B live_stream.py >receipts/trace.jsonl
python3 -B score_stream.py receipts . retain.json >receipts/verdict.json
echo "recorded" "$(date -u)"
