#!/bin/bash
set -euo pipefail
test ! -e prices
test ! -e trial.json
bash lock.sh |cmp - LOCK.sha256
shasum -a 256 -c RESTART.sha256
shasum -a 256 -c FIRST.sha256
export PYTHONPATH=.:../phase_four:../phase_prices OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1;
echo "[run-contract] run_name=iw11-phase-fit-replay pairs_input_spec=LOCK.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../phase_many/observed device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
nice -n 10 python3 -B test_choose.py
nice -n 10 python3 -B once.py --run
nice -n 10 python3 -B once.py >agreement.json
nice -n 10 python3 -B certificate.py >verdict.json
head -6 verdict.json
