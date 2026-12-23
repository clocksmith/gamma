#!/bin/bash
# PLAN.md's size test. Set MODEL to the checkpoint folder. usage: write.sh NAME
set -uo pipefail
umask 077
: "${MODEL:?}"
name=$1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
test ! -e "$name" || { echo "$name exists"; exit 1; }
sha256sum --quiet -c WRITE.sha256 || { echo 9 > "$name.status"; exit 1; }
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 64000000; do sleep 20; done
echo "[run-contract] run_name=state_write_$name pairs_input_spec=requests.jsonl[:60] resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=smallest_file_first_until_one_holds runtime_mode=cpu sweep_mode=after_train" > "$name.log"
rc=0
nice -n 12 python3 -Bu write.py "$name" requests.jsonl locked k512b4.stlr k1024b4.stlr k2048b4.stlr full4.stlr --adapter state --count 60 --window 1152 --answer 64 >> "$name.log" 2>&1 || rc=$?
echo "$rc" > "$name.status"
