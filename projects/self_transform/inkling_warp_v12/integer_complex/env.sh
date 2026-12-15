#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OMP_DYNAMIC=false OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=$PWD/../lifts:$PWD/../siblings:$PWD/../integer_bridge:$PWD/../narrow_merge:$PWD/../narrow_cpu
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
if [[ $(uname -s) == Darwin ]];then export OMP_NUM_THREADS=1;else export OMP_NUM_THREADS=6;fi
echo "[run-contract] run_name=iw12-integer-complex pairs_input_spec=GS12-ABC resume_from=none resume_stage=none decode=greedy eval_dataset_paths=PLAN.sha256 device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train" >&2
