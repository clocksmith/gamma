#!/bin/bash
set -euo pipefail
: "${MODEL:?verified text checkpoint}"
: "${CONTROL:?directory containing completed LoRA fits}"
: "${TESTED:?directory containing completed signed fits}"
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum -c CHECK.sha256
test -s "$TESTED/verdict.json"
test -s "$CONTROL/verdict.json"
test ! -e measured.json
echo "[run-contract] run_name=iw11-independent-integer pairs_input_spec=signed-packets resume_from=none resume_stage=none decode=binary eval_dataset_paths=execution-traces device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
ulimit -v 1048576
/usr/bin/time -v nice -n 19 timeout 300s python3 -B independent_fields.py "$TESTED/runs" "$CONTROL/runs" > measured.json
