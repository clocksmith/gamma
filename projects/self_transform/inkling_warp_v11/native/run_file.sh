#!/bin/bash
set -euo pipefail
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES=''
echo "[run-contract] run_name=iw11-half-displacement pairs_input_spec=v10_factors resume_from=none resume_stage=none decode=binary eval_dataset_paths=manifest.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c PROJECTION.sha256
sha256sum -c FIRST.sha256
sha256sum -c SECOND.sha256
test ! -e observed.json
ulimit -v 262144
gcc -std=c11 -O3 -Wall -Wextra -Werror -march=native -ffp-contract=off -fPIC -shared displacements.c -o displacements.so -lm
nice -n 19 timeout 180s python3 -B projection.py > observed.json
