#!/bin/bash
# PLAN.md's runs. Set MODEL to the checkpoint folder. usage: examples.sh long | dev-STYLE | STYLE, a style being answers, steps, slice, one or taught
set -uo pipefail
umask 077
: "${MODEL:?}"
name=$1
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
cd "$(dirname "$0")"
out=examples-$name
window=
case $name in  # 1,152 positions and what the examples add, so a thought has the same room as in every other arm
  long) run=(long_check.py "$out" dev-taught.jsonl dev-steps.jsonl) ;;
  answers|dev-answers) window=1890 ;;
  steps|dev-steps) window=2245 ;;
  slice|dev-slice) window=2145 ;;
  one|dev-one) window=1535 ;;
  taught|dev-taught) window=2564 ;;
  *) echo "usage: examples.sh long | dev-STYLE | STYLE"; exit 2 ;;
esac
test -z "$window" || run=(bins.py "$out" "$name.jsonl" stock-0.1 --adapter state --window "$window" --answer 64)
test ! -e "$out" || { echo "$out exists"; exit 1; }
until test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 64000000; do sleep 20; done
sha256sum --quiet -c EXAMPLES.sha256 || { echo 9 > "$out.status"; exit 1; }  # after the wait, so nothing can change during it
echo "[run-contract] run_name=state_$out pairs_input_spec=${run[2]} resume_from=none resume_stage=none decode=greedy eval_dataset_paths=${run[2]} device=cpu schedule=one_arm runtime_mode=cpu sweep_mode=after_train" > "$out.log"
rc=0
nice -n 12 python3 -Bu "${run[@]}" >> "$out.log" 2>&1 || rc=$?
echo "$rc" > "$out.status"
