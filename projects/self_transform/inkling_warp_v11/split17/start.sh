#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-split pairs_input_spec=panels.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=panels.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c QUERY.sha256
sha256sum -c TRAIN.sha256
cmp TRAIN.sha256 "$CONTROL/LOCK.sha256"
cmp QUERY.sha256 "$QUERY/LOCK.sha256"
source prepare.sh
python3 -B test_joint.py
g=binding-S2
python3 -B q17_score.py "$g" "$QUERY/runs" "$CONTROL/runs" . |cmp - "$QUERY/runs/$g.receipt.json"
mkdir query-output
cp -R "$QUERY/runs/$g" "$QUERY/runs/$g.trace.jsonl" "$QUERY/runs/$g.receipt.json" query-output/
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir records
nice -n 10 timeout 120m python3 -B run_joint.py >records/trace.jsonl
python3 -B score_joint.py records query-output . >records/verdict.json
