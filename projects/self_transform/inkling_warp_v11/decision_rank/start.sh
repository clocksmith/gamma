#!/bin/bash
set -euo pipefail
: "${MODEL:?pinned model}"
: "${FIRST:?BF01 directory}"
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
echo "[run-contract] run_name=iw11-rank pairs_input_spec=512-fit-features resume_from=none resume_stage=none decode=restricted-64 eval_dataset_paths=BF01-nearest-training-features device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
test ! -e lower.json
ulimit -v 4194304
python3 -B test_rank.py "$FIRST"
python3 -B upper.py "$FIRST"/runs check.u16 >check.json
cmp check.u16 inverse.u16
cmp check.json upper.json
python3 -B lower.py "$FIRST"/runs >lower.json
python3 -B check_rank.py "$FIRST" . --checkpoint >recomputed.json
cat recomputed.json
