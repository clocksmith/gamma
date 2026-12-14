#!/bin/bash
set -euo pipefail
export PYTHONPATH=.:../complex_lora:../complex_budget:../peft_live:../peft_check:../duel
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
echo "[run-contract] run_name=iw11-phase-pencil pairs_input_spec=LOCK.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../peft_check/pins.json,../phase_path/measured device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e results
bash lock.sh |cmp - LOCK.sha256
nice -n 10 python3 -B test_pen.py
nice -n 10 python3 -B measure_pen.py --public-factors
nice -n 10 python3 -B grade_pen.py >verdict.json
nice -n 10 python3 -B tables_pen.py >TABLES.md
