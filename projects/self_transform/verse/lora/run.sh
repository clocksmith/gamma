#!/bin/bash
# PLAN.md's training on Jupiter, beside other work and under a memory cap.
set -uo pipefail
umask 077
cd "$(dirname "$0")"
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null TOKENIZERS_PARALLELISM=false
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false ODD=$PWD/odd_train.py
sha256sum --quiet -c MADE.sha256 || { echo 9 > train.status; exit 1; }
mkdir trained || exit 1
nice -n 12 python3 -Bu train.py data trained > trained/events.jsonl 2> train.log
echo $? > train.status
