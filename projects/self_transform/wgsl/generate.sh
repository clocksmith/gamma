#!/bin/bash
# Run from a worker copy that holds the helper screen's worker files, beside expert.so and verified.json.
# usage: generate.sh OUT ARM...
set -euo pipefail
umask 077
out=$1; shift
test ! -e "$out"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
for f in WORKER THINK PASSES WGSL; do sha256sum --quiet -c $f.sha256; done
echo "[run-contract] run_name=wgsl_$(basename "$out") pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=$(IFS=,; echo "$*") runtime_mode=cpu sweep_mode=after_train"
: "${MODEL:?provisioned Inkling directory}"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
exec nice -n 12 python3 -Bu generate.py requests.jsonl "$out" --notes notes.txt --arms "$@"
