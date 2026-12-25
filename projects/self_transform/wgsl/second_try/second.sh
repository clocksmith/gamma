#!/bin/bash
# One step of PLAN.md on Jupiter's processor, in the whole-shader test's folder. MODEL is the checkpoint folder.
# usage: second.sh NAME QUESTIONS.jsonl TRIES.jsonl ARM...   MADE.sha256 names the first test's files, SECOND.sha256 the ones added here
set -uo pipefail
umask 077
: "${MODEL:?}"
name=run-$1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
for old in "$name" "$name.log" "$name.status" "$name.asked.jsonl"; do test ! -e "$old" || { echo "$old exists"; exit 1; }; done
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt "${FREE:-70000000}"; do sleep 20; done
sha256sum --quiet -c MADE.sha256 SECOND.sha256 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
nice -n 12 python3 -Bu again.py "$name" "$2" "$3" "${@:4}" >> "$name.log" 2>&1
echo $? > "$name.status"
