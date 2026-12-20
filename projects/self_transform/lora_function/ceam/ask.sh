#!/bin/bash
# Run from a copy of the WGSL worker folder that also holds this folder's files. usage: ask.sh OUT ARM... [--adapter FOLDER --masks 111 ...]
set -euo pipefail
umask 077
out=$1; shift
test ! -e "$out"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1
for f in WORKER THINK PASSES WGSL FREEZE; do sha256sum --quiet -c $f.sha256; done
echo "[run-contract] run_name=ceam_$(basename "$out") pairs_input_spec=short.jsonl,long.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=short.jsonl,long.jsonl device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=after_train"
: "${MODEL:?provisioned Inkling directory}"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
exec nice -n 12 python3 -Bu ask.py "$out" "$@"
