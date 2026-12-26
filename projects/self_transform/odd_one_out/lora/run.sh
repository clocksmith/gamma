#!/bin/bash
# PLAN.md on Jupiter: train beside other work under a memory cap, then ask the 236 puzzles when the processor run before it has ended.
set -uo pipefail
umask 077
cd "$(dirname "$0")"
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null TOKENIZERS_PARALLELISM=false
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
sha256sum --quiet -c MADE.sha256 || { echo 9 > train.status; exit 1; }
mkdir trained || exit 1
echo "[run-contract] run_name=odd_lora pairs_input_spec=data/train.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=data/held.jsonl device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=live" > train.log
nice -n 12 python3 -Bu train.py data trained > trained/events.jsonl 2>> train.log
echo $? > train.status
