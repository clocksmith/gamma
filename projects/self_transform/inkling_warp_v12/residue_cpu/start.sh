#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-full-domain-speed pairs_input_spec=domain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=trials.json,observed.jsonl device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c --quiet LOCK.sha256
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 OMP_DYNAMIC=false
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES=''
export SMALL=$PWD/covered.so
gcc -std=c11 -O3 -fopenmp -fPIC -shared -Wall -Wextra -Werror -march=native covered.c gqa_pair.c residue.c -lcrypto -o "$SMALL"
nice -n 15 python3 -B check_fine.py > amd-check.json
cmp <(sed 's/"bits": 512/"bits": 0/' amd-check.json) mac-check.json
if test "$1" = --checks;then exit;fi
test "$1" = --time
test ! -e amd.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
nice -n 15 python3 -B handoff.py --send "$MODEL"|nice -n 10 timeout 300s python3 -B race.py --registered >amd.json
python3 -B judge_race.py amd.json observed.jsonl >verdict.json
cat verdict.json
