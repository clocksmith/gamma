#!/bin/bash
# PLAN.md's two processes on the 120 new questions. Set MODEL to the checkpoint folder. usage: screen.sh screen|rivals
set -uo pipefail
umask 077
: "${MODEL:?}"
name=$1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
test ! -e "$name" || { echo "$name exists"; exit 1; }
case $name in
  screen) run=(screen_bins.py screen requests.jsonl --window 1152 --answer 64 --max-losses 3 --state state --file k512b4.stlr) ;;
  rivals) run=(bins.py rivals requests.jsonl stock-brief stock-0.05 --adapter state --window 1152 --answer 64) ;;
  *) echo "usage: screen.sh screen|rivals"; exit 2 ;;
esac
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 64000000; do sleep 20; done
sha256sum --quiet -c SCREEN.sha256 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
echo "[run-contract] run_name=state_fresh_$name pairs_input_spec=requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=requests.jsonl device=cpu schedule=arms_alternate_by_batch runtime_mode=cpu sweep_mode=after_train" > "$name.log"
rc=0
nice -n 12 python3 -Bu "${run[@]}" >> "$name.log" 2>&1 || rc=$?
echo "$rc" > "$name.status"
