#!/bin/bash
# QUICK.md's round for one skill. Set MODEL to the checkpoint folder. The folder holds PINS.sha256 and every file that it names.
# usage: quick.sh NAME OPTIONS..., with quick.py's own options. Row 14's pins name this file as it was when it took five fixed options.
set -uo pipefail
umask 077
: "${MODEL:?}"
name=quick-$1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
test ! -e "$name" || { echo "$name exists"; exit 1; }
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 64000000; do sleep 20; done
sha256sum --quiet -c PINS.sha256 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
echo "[run-contract] run_name=$name pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=arms_in_turn runtime_mode=cpu sweep_mode=after_train" > "$name.log"
rc=0
nice -n 12 python3 -Bu quick.py "$name" requests.jsonl examples.jsonl --adapter lora "${@:2}" >> "$name.log" 2>&1 || rc=$?
echo "$rc" > "$name.status"
