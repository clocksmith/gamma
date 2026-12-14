#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo "[run-contract] run_name=iw12-direct pairs_input_spec=../response/domain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../range,../generation/functions-run,matrices.jsonl device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train" >&2
shasum -a 256 -c LOCK.sha256 >/dev/null
shasum -a 256 -c CONTROLS.sha256 >/dev/null
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=$PWD:$PWD/../range:$PWD/../stress:$PWD/../residues:$PWD/../inference:$PWD/../gqa_cpu:$PWD/../response:$PWD/../generation:$PWD/../lifts:$PWD/../siblings:$PWD/../packed_cpu:$PWD/../learn:$PWD/../turns:$PWD/../../inkling_warp_v11/peft_live:$PWD/../../inkling_warp_v11/peft_check:$PWD/../../inkling_warp_v11/duel
nice -n 15 python3 -B controls.py
