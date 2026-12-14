#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-home-native pairs_input_spec=PANEL.json resume_from=none resume_stage=none decode=one_of_56 eval_dataset_paths=home.csv,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e runs
test ! -e trace.jsonl
sha256sum -c LOCK.sha256
sha256sum -c PT.sha256
sha256sum -c HEAD.sha256
sha256sum -c PANEL.sha256
python3 -B -c "import json; q=json.load(open('agreement.json')); assert q['allow_second_source'] and q['new_logger']==json.load(open('eligibility.json'))['arm']"
python3 -B eligible.py calibration-score.json|cmp - eligibility.json
python3 -B draw.py home.csv|cmp - PANEL.json
source prepare.sh
source build.sh
export DIRECT_LIB="$work_native/direct.so"
cleanup_race() {
    if test -f "$DIRECT_LIB";then unlink "$DIRECT_LIB";fi
    cleanup_orbit
}
trap cleanup_race EXIT
gcc -std=c11 -O3 -Wall -Werror -march=native -fPIC -shared direct.c -o "$DIRECT_LIB"
nice -n 10 python3 -B -m unittest test_native test_fit test_stats test_transfer
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
python3 -B public_input.py home.csv | nice -n 10 timeout 150m python3 -B home.py >trace.jsonl
python3 -B judge.py . home.csv >verdict.json
sha256sum runs/selection.json verdict.json
