#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=6 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
echo "[run-contract] run_name=iw12-narrow-clock pairs_input_spec=HCVD-rank4 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../narrow_merge/schedule.json,../narrow_merge/direct.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c --quiet LOCK.sha256
test ! -e amd.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
test -d "$MODEL"
grep -q 'avx512f' /proc/cpuinfo
nice -n 15 bash build.sh --checks >test-amd.json
cmp <(sed 's/"bits": 512/"bits": 0/' test-amd.json) test-arm.json
if [ "$1" = --test ];then exit;fi
test "$1" = --time
nice -n 15 python3 -B ../response/handoff.py --send "$MODEL" |nice -n 10 timeout 300s bash build.sh --time >amd.json
python3 -B audit_fast.py amd.json >amd-verified.json
python3 -B - <<'PY'
import json
v=json.load(open('amd-verified.json'))
print('Verified changes',v['verified_changes'],'pass',v['millisecond_gate'])
for m in v['measures']:
 print(m['mode'],m['index'],m['all_ms'])
PY
