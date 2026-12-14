#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo "[run-contract] run_name=iw12-residues pairs_input_spec=../response/domain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../generation/functions-run device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train" >&2
bash lock.sh|cmp - LOCK.sha256
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=$PWD:$PWD/../inference:$PWD/../gqa_cpu:$PWD/../response:$PWD/../generation:$PWD/../lifts:$PWD/../siblings:$PWD/../packed_cpu:$PWD/../learn:$PWD/../turns:$PWD/../../inkling_warp_v11/peft_live:$PWD/../../inkling_warp_v11/peft_check:$PWD/../../inkling_warp_v11/duel
d=$(mktemp -d)
export SMALL=$d/words.so
trap 'unlink "$SMALL" && rmdir "$d"' EXIT
cc -O3 -fPIC -shared -Wall -Wextra -Werror -I../lifts -std=c11 residue.c -o "$SMALL"
nice -n 15 python3 -B enumerate_codes.py --native|cmp - codes.json
nice -n 15 python3 -B measure_codes.py --test|cmp - test.json
if test "$1" = --test; then exit 0; fi
test "$1" = --weights
nice -n 15 python3 -B measure_codes.py --weights
