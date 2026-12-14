#!/bin/bash
set -euo pipefail
test ! -e initial.json
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES=''
sha256sum -c PLAN.sha256
sha256sum -c PROBE.sha256
echo "[run-contract] run_name=iw11-output-words pairs_input_spec=no-prompts resume_from=none resume_stage=none decode=none eval_dataset_paths=none device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
(ulimit -v 1048576;nice -n 19 timeout 90s python3 -B -m unittest test_fold;nice -n 19 timeout 90s python3 -B calibrate.py >initial.json)
python3 -B bound.py initial.json
