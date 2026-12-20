#!/bin/bash
# Run from the worker copy. generate.sh's environment, with the LoRA added by lora/serve.py.
set -euo pipefail
umask 077
test ! -e lora1
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1
: "${MODEL:?provisioned Inkling directory}" "${LORA:?step-132.pt}"
export LORA
export LORA_SHA=4d29fe9428f90bee669f05370faf693dd7de426e91c7a339c5e95e7ccdeae18e
for f in WORKER THINK PASSES WGSL DIRECT; do sha256sum --quiet -c $f.sha256; done
echo "[run-contract] run_name=wgsl_lora1 pairs_input_spec=requests.jsonl resume_from=$LORA resume_stage=step-132 decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=$(IFS=,; echo "$*") runtime_mode=cpu sweep_mode=after_train"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 62914560
nice -n 12 python3 -Bu lora/serve.py requests.jsonl lora1 --notes notes.txt --arms "$@"
