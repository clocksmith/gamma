#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
echo "[run-contract] run_name=iw12-two-byte-controls pairs_input_spec=HCVD-rank4 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../narrow_merge/schedule.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c --quiet LOCK.sha256
sha256sum -c --quiet CHECK.sha256
test ! -d first
test -d "$MODEL"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
export OMP_NUM_THREADS=6 OMP_DYNAMIC=false OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES='' ROCM_VISIBLE_DEVICES=''
nice -n 15 python3 -B audit.py mac|cmp - checked-mac.json
bash run.sh fixture
measure(){
 local order=$1 method=$2
 echo "$order" "$method" "$(date -u +%FT%TZ)"
 nice -n 15 python3 -B ../response/handoff.py --send "$MODEL" |timeout 4m bash run.sh "$method" "$order" >"$order/$method.json"
}
mkdir first second verify
for task in backed sparse index embedded;do measure first "$task";done
for task in embedded index sparse backed;do measure second "$task";done
measure verify backed-check
python3 -B audit.py both >checked-both.json
python3 -B - <<'PY'
import json
q=json.load(open('checked-both.json'))
for mode,arms in q['runs'].items():
    for label,x in arms.items():print(mode,label,x['changes'])
print('Comparative criteria', [k for k,v in q['comparisons'].items() if v['passes']])
PY
