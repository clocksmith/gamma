#!/bin/bash
# swift/write/PLAN.md on Jupiter. Run from the folder holding Swift's worker files, compact.py and this folder's files. usage: write.sh OUT
set -uo pipefail
umask 077
out=$1
test ! -e "$out" || exit 1
: "${MODEL:?provisioned Inkling directory}"
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
sha256sum --quiet -c WRITE.sha256 || { echo 9 > "$out.status"; exit 1; }
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 64000000; do sleep 20; done
echo "[run-contract] run_name=swift_write_$out pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=files_alternate_by_batch runtime_mode=cpu sweep_mode=after_train" > "$out.log"
rc=0
nice -n 12 python3 -Bu write.py requests.jsonl "$out" edits/full8.stlr edits/full4.stlr edits/k256b4.stlr --adapter adapters/r4 --count 120 >> "$out.log" 2>&1 || rc=$?
echo "$rc" > "$out.status"
