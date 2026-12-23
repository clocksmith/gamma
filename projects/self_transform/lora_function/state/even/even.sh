#!/bin/bash
# PLAN.md's runs: one file cut the ordinary way, on the 120 questions of ../fresh. Set MODEL to the checkpoint folder.
# usage: even.sh r2b4|r3b3|r1b8|r4b2|r8b1
set -uo pipefail
umask 077
: "${MODEL:?}"
file=$1
case $file in r2b4|r3b3|r1b8|r4b2|r8b1) ;; *) echo "usage: even.sh r2b4|r3b3|r1b8|r4b2|r8b1"; exit 2 ;; esac
name=even-$file
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
test ! -e "$name" || { echo "$name exists"; exit 1; }
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 64000000; do sleep 20; done
sha256sum --quiet -c EVEN.sha256 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
echo "[run-contract] run_name=state_$name pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=one_arm runtime_mode=cpu sweep_mode=after_train" > "$name.log"
rc=0
nice -n 12 python3 -Bu bins.py "$name" requests.jsonl file-0.1 --adapter state --window 1152 --answer 64 --file "$file.stlr" >> "$name.log" 2>&1 || rc=$?
echo "$rc" > "$name.status"
