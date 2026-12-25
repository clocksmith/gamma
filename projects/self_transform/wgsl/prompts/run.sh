#!/bin/bash
# One block of PLAN.md on Jupiter's processor. MODEL is the checkpoint folder. The folder holds MADE.sha256 and every file that it names.
# usage: run.sh block1|block2|practice
set -uo pipefail
umask 077
: "${MODEL:?}"
name=run-$1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
for old in "$name" "$name.log" "$name.status"; do test ! -e "$old" || { echo "$old exists"; exit 1; }; done
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt "${FREE:-64000000}"; do sleep 20; done
sha256sum --quiet -c MADE.sha256 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
nice -n 12 python3 -Bu worker.py "$name" "$1.jsonl" >> "$name.log" 2>&1
echo $? > "$name.status"
