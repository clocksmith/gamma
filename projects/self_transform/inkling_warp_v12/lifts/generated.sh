#!/bin/bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
echo "[run-contract] run_name=iw12-generated pairs_input_spec=generated_2x3072_and_2304x3072 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=generated device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
: "${LIFT:?path for the private compiled kernel}"
cc -O3 -std=c11 -Wall -Wextra -Werror -fPIC -shared pair.c -o "$LIFT"
nice -n 10 python3 -B test_grid.py
nice -n 10 python3 -B smoke.py >generated.json
