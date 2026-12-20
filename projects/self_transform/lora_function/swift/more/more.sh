#!/bin/bash
# Run from a copy of the swift worker folder that also holds this folder's files. usage: more.sh REQUESTS SETTINGS OUT
set -euo pipefail
umask 077
data=$1; tuned=$2; out=$3
test ! -e "$out"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1
for f in WORKER THINK PASSES BRIEF FREEZE MORE DATA; do sha256sum --quiet -c $f.sha256; done
echo "[run-contract] run_name=swift_more_$(basename "$out") pairs_input_spec=$data resume_from=none resume_stage=none decode=greedy eval_dataset_paths=$data device=cpu schedule=interleaved runtime_mode=cpu sweep_mode=after_train"
: "${MODEL:?provisioned Inkling directory}"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
exec nice -n 12 python3 -Bu more.py "$data" "$out" --adapter adapters/r4 --tuned "$tuned"
