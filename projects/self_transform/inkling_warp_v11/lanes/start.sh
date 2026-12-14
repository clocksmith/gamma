#!/bin/bash
set -euo pipefail
: "${MODEL:?pinned model}"
: "${FIRST:?BF01 directory}"
: "${SECOND:?FQ01 directory}"
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
echo "[run-contract] run_name=iw11-lanes pairs_input_spec=three-frozen-readouts resume_from=none resume_stage=none decode=coefficient-equality eval_dataset_paths=BF01.bin,binary.bin,fit.bin device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
test -s "$FIRST/verdict.json"
test -s "$FIRST/audit.json"
test -s "$SECOND/verdict.json"
test -s "$SECOND/audit.json"
test ! -e trace.jsonl
test ! -e targets.json
ulimit -v 4194304
gcc -O3 -march=native -Wall -Wextra -Werror -std=c11 -shared -fPIC rows.c -o rows.so
python3 -B test_rows.py
python3 -B target.py >targets.json
python3 -B measure.py >trace.jsonl
python3 -B judge_lanes.py . "$FIRST/runs" "$SECOND/runs" >verdict.json
