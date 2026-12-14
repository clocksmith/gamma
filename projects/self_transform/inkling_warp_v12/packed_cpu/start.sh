#!/bin/bash
set -euo pipefail
sha256sum -c LOCK.sha256
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
export LIFT="$PWD/fast12.so"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
test ! -e amd.json
echo "[run-contract] run_name=iw12-cpu-words pairs_input_spec=bench12.py resume_from=none resume_stage=none decode=greedy eval_dataset_paths=generated device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
gcc -std=c11 -march=native -fopenmp -O3 -fPIC -shared -Wall -Wextra -Werror vector.c -lcrypto -o fast12.so
nice -n 15 python3 -B test_packed.py >amd-check.json
cmp <(sed 's/"bits": 512/"bits": 0/' amd-check.json) arm-check.json
nice -n 15 python3 -B bench12.py >amd.json
python3 -B analyze12.py arm.json amd.json >timings.json
cat timings.json
