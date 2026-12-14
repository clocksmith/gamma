#!/bin/bash
set -euo pipefail
test "$#" -eq 1 && test "$1" == --public-factors || exit 2
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-native-loop pairs_input_spec=transcripts.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=transcripts.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c PUBLIC.sha256
sha256sum -c TRAIN.sha256
source prepare.sh
python3 -B loop_inputs.py |cmp - input.json
python3 -B test_loop.py
python3 -B test_grid.py
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir observed
date -u
nice -n 10 timeout 59m python3 -B -u loop_live.py --public-factors >observed/trace.jsonl
python3 -B loop_judge.py observed end >observed/verdict.json
date -u
