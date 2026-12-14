#!/bin/bash
set -euo pipefail
: "${MODEL:?pinned model}"
: "${FIRST:?BF01 directory}"
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
echo "[run-contract] run_name=iw11-finite pairs_input_spec=512-fit-features resume_from=none resume_stage=none decode=restricted-64 eval_dataset_paths=BF01-nearest-training-features device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
test ! -d runs
ulimit -v 4194304
python3 -B test_finite.py
python3 -B interpolate.py runs >meta.json
python3 -B assess.py "$FIRST" . --checkpoint >verdict.json
tail -8 verdict.json
