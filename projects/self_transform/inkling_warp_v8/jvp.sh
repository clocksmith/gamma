#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6
: "${MODEL:?}"
echo "[run-contract] run_name=cl01-jvp pairs_input_spec=cases.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=$1 device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c jvp.sha256
test ! -e "$2"
gcc -O3 -fopenmp -fPIC -shared -Wall -Werror expert.c -lm -o expert.so
node offline.mjs "$1"
nice -n 10 timeout 6m python3 -B slopes.py "$1" >"$2"
