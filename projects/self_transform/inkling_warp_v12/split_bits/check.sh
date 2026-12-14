#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo "[run-contract] run_name=iw12-split-bits pairs_input_spec=../response/domain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../stress,../generation/functions-run device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train" >&2
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=$PWD:$PWD/../range:$PWD/../stress:$PWD/../residues:$PWD/../inference:$PWD/../gqa_cpu:$PWD/../response:$PWD/../generation:$PWD/../lifts:$PWD/../siblings:$PWD/../packed_cpu:$PWD/../learn:$PWD/../turns:$PWD/../../inkling_warp_v11/peft_live:$PWD/../../inkling_warp_v11/peft_check:$PWD/../../inkling_warp_v11/duel
IMAGES=$(mktemp -d)
export IMAGES

trap 'for f in "$IMAGES"/{total.c,more.c,s23.so,s16.so,s9.so,b3.so,b7.so};do if test -f "$f";then unlink "$f";fi;done;rmdir "$IMAGES"' EXIT
bash compile.sh "$IMAGES"
nice -n 15 python3 -B split_check.py "$1"
