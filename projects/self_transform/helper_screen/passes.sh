#!/bin/bash
# Exploratory arm. Run from a worker copy that stage_think.sh extended, beside expert.so and verified.json.
# usage: passes.sh REQUESTS OUT LEVEL MOST_THINKING_TOKENS PASSES...
set -euo pipefail
umask 077
data=$1; out=$2; level=$3; cap=$4; shift 4
test -e "$data"
test ! -e "$out"
test $# -ge 1
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
sha256sum --quiet -c WORKER.sha256
sha256sum --quiet -c THINK.sha256
sha256sum --quiet -c PASSES.sha256
echo "[run-contract] run_name=helper_screen_passes_$(basename "$out") pairs_input_spec=$data resume_from=none resume_stage=none decode=greedy eval_dataset_paths=$data device=cpu schedule=A_then_B runtime_mode=cpu sweep_mode=after_train"
: "${MODEL:?provisioned Inkling directory}"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
test -e expert.so
test -e verified.json
exec nice -n 12 python3 -Bu passes.py "$data" "$out" --level "$level" --cap "$cap" --passes "$@"
