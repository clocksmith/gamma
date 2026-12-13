#!/bin/bash
set -euo pipefail
: "${MODEL:?pinned text checkpoint directory}"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
sha256sum -c LOCK.sha256
test ! -e distance.json
test ! -e independent.json
echo "[run-contract] run_name=iw11-coupling-extent pairs_input_spec=single-projection resume_from=none resume_stage=none decode=none eval_dataset_paths=none device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
ulimit -v 1048576
nice -n 19 timeout 120s python3 -B test_proof.py
/usr/bin/time -v nice -n 19 timeout 120s python3 -B bound.py >distance.json
/usr/bin/time -v nice -n 19 timeout 120s python3 -B check.py distance.json --rebuild >independent.json
