#!/bin/bash
set -euo pipefail
test "$#" -eq 1 && test "$1" == --public-factors || { echo 'Pass --public-factors for in-memory data reads of the nine pinned adapters.'; exit 2; }
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-public-peft pairs_input_spec=retain.json,pins.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c TRAIN.sha256
source prepare.sh
python3 -B test_peft.py
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir receipts
date -u
nice -n 10 timeout 80m python3 -u -B peft_session.py --public-factors >receipts/trace.jsonl
python3 -B peft_score.py receipts . retain.json >receipts/verdict.json
date -u
