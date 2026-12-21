#!/bin/bash
# Run from a copy of #7's worker folder that also holds compact.py, near_file.py and file/adapter_model.safetensors, the compact file.
# usage: near_file.sh OUT
set -euo pipefail
umask 077
out=$1
test ! -e "$out"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c NEAR.sha256
echo "[run-contract] run_name=file_near_$(basename "$out") pairs_input_spec=neighbors.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=neighbors.jsonl device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=after_train"
: "${MODEL:?provisioned Inkling directory}"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
exec nice -n 12 python3 -Bu near_file.py "$out" file
