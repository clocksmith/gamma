#!/bin/bash
# PLAN.md's one run. Set MODEL to the checkpoint folder. usage: beside.sh
set -uo pipefail
umask 077
: "${MODEL:?}"
name=beside1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
test ! -e "$name" || { echo "$name exists"; exit 1; }
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 64000000; do sleep 20; done
sha256sum --quiet -c BESIDE.sha256 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
echo "[run-contract] run_name=state_$name pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=written_beside_beside_written runtime_mode=cpu sweep_mode=after_train" > "$name.log"
rc=0
nice -n 12 python3 -Bu beside.py "$name" requests.jsonl r2b4.stlr >> "$name.log" 2>&1 || rc=$?
echo "$rc" > "$name.status"
