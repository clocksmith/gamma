#!/bin/bash
# Run from a copy of the helper-screen think worker that also holds brief.py, BRIEF.sha256 and this folder's files.
# usage: teach.sh REQUESTS LOCKED_STOCK_CALLS ADAPTERS OUT
set -euo pipefail
umask 077
data=$1; locked=$2; adapters=$3; out=$4
test ! -e "$out"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
for f in WORKER THINK PASSES BRIEF FREEZE; do sha256sum --quiet -c $f.sha256; done
(cd "$adapters" && sha256sum --quiet -c "$OLDPWD/ADAPTERS.sha256")
test "$(sha256sum < "$data" | cut -d' ' -f1)" = cd7a5b2c8ce0dfb7e030121bd648a941ce63ce172989ca95a560baa891080639
test "$(sha256sum < "$locked" | cut -d' ' -f1)" = a7996d5a6ee128c6a3ee1da30c0a6f898709a9d1345d34d2b6c67a27eb082d38
echo "[run-contract] run_name=swift_$(basename "$out") pairs_input_spec=$data resume_from=none resume_stage=none decode=greedy eval_dataset_paths=$data device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=after_train"
: "${MODEL:?provisioned Inkling directory}"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
exec nice -n 12 python3 -Bu teach.py "$data" "$out" --adapters "$adapters" --locked "$locked"
