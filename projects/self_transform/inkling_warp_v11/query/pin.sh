#!/bin/bash
set -euo pipefail
: "${MODEL:?model required}"
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
test ! -e pins.json
sha256sum -c PIN_CODE.sha256
echo "[run-contract] run_name=iw11-query-words pairs_input_spec=query-only resume_from=none resume_stage=none decode=none eval_dataset_paths=none device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
(ulimit -v 1048576;nice -n 19 timeout 120s python3 -B reference.py >pins.json)
nice -n 19 timeout 120s python3 -B check_query.py
