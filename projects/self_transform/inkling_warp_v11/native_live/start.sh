#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
echo "[run-contract] run_name=iw11-native-live pairs_input_spec=transcripts.json,retain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=transcripts.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c LOOP.sha256
sha256sum -c PUBLIC.sha256
sha256sum -c TRAIN.sha256
export CELLS_LIB="$PWD/cells.so"
gcc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -fPIC -shared native_joint/strip.c native_joint/paths.c -o "$CELLS_LIB" -lm
if [[ "$#" == 1 && "$1" == --smoke ]];then
    nice -n 10 python3 -B test_live.py --arrays
    python3 -B -c 'import full_live'
    exit 0
fi
test "$#" -eq 1 && test "$1" == --public-factors || exit 2
python3 -B -c 'import json; assert len(json.load(open("eligible.json"))["arms"])==2'
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
test "$(df -Pk /dev/shm |tail -1 |awk '{print $4}')" -gt 4194304
source prepare.sh
python3 -B loop_inputs.py |cmp - input.json
python3 -B test_live.py
mkdir observed
date -u
nice -n 10 timeout 109m python3 -B -u full_live.py --public-factors >observed/trace.jsonl
python3 -B live_grade.py observed >observed/verdict.json
date -u
