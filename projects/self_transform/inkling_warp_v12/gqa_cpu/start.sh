#!/bin/bash
set -euo pipefail
umask 077
sha256sum -c --quiet LOCK.sha256
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
export LIFT="$PWD/packed_gqa.so"
echo "[run-contract] run_name=iw12-gqa-cpu pairs_input_spec=domain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=registered-digests device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
gcc -std=c11 -march=native -fopenmp -O3 -fPIC -shared -Wall -Wextra -Werror packed_gqa.c gqa_pair.c -lcrypto -o packed_gqa.so
nice -n 15 python3 -B test_engine.py > amd-check.json
cmp <(sed 's/"bits": 512/"bits": 0/' amd-check.json) arm-check.json
if test "$1" = --checks;then exit 0;fi
test "$1" = --time
test "$#" = 2
test ! -e amd-gqa.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
test -f "$2/closing.json"
nice -n 10 python3 -B handoff.py --send "$MODEL" |nice -n 10 python3 -B measure_gqa.py "$2" domain.json > amd-gqa.json
nice -n 15 python3 -B verify_gqa.py amd-gqa.json "$2" domain.json > verdict-gqa.json
cat verdict-gqa.json
