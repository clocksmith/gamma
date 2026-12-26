#!/bin/bash
# which.py on Jupiter's processor, in ../trial.sh's folder. MODEL is the checkpoint folder.
set -uo pipefail
umask 077
: "${MODEL:?}"
name=which-$1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
for old in "$name" "$name.log" "$name.status"; do test ! -e "$old" || { echo "$old exists"; exit 1; }; done
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt "${FREE:-75000000}"; do sleep 20; done
sha256sum --quiet -c PINS.sha256 || { echo 9 > "$name.status"; exit 1; }
nice -n 12 python3 -Bu which.py "$name" texts-practice.jsonl which-requests.jsonl --dense dense --experts experts "${@:2}" >> "$name.log" 2>&1
echo $? > "$name.status"
