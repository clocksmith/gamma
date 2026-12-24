#!/bin/bash
# PLAN.md's screen. Set MODEL to the checkpoint folder. The folder holds PINS.sha256 and every file that it names. usage: screen.sh NAME QUESTIONS.jsonl
set -uo pipefail
umask 077
: "${MODEL:?}"
name=calls-$1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
test ! -e "$name" || { echo "$name exists"; exit 1; }
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 64000000; do sleep 20; done
sha256sum --quiet -c PINS.sha256 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
echo "[run-contract] run_name=$name pairs_input_spec=$2 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=$2 device=cpu schedule=six_arms_in_turn runtime_mode=cpu sweep_mode=after_train" > "$name.log"
rc=0
nice -n 5 python3 -Bu screen.py "$name" "$2" >> "$name.log" 2>&1 || rc=$?
echo "$rc" > "$name.status"
