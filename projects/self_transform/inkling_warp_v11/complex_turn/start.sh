#!/bin/bash
set -euo pipefail
test "$#" -eq 1 && test "$1" == --public-factors || exit 2
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-public-turn pairs_input_spec=turns.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=turns.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c PUBLIC.sha256
sha256sum -c TRAIN.sha256
source prepare.sh
python3 -B test_turn.py
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir observed
date -u
nice -n 10 timeout 65m python3 -u -B turn_session.py --public-factors >observed/trace.jsonl
python3 -B turn_score.py observed . >observed/verdict.json
date -u
