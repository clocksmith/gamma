#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo "[run-contract] run_name=iw12-bands pairs_input_spec=../response/domain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../carry,../generation/functions-run device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train" >&2
bash lock.sh|cmp - LOCK.sha256
shasum -a 256 -c LOCK.sha256 >/dev/null
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=$PWD:$PWD/../carry:$PWD/../range:$PWD/../stress:$PWD/../residues:$PWD/../inference:$PWD/../gqa_cpu:$PWD/../response:$PWD/../generation:$PWD/../lifts:$PWD/../siblings:$PWD/../packed_cpu:$PWD/../learn:$PWD/../turns:$PWD/../../inkling_warp_v11/peft_live:$PWD/../../inkling_warp_v11/peft_check:$PWD/../../inkling_warp_v11/duel
d=$(mktemp -d)
export DIRECT=$d/direct.so
trap 'if test -e "$DIRECT";then unlink "$DIRECT";fi;rmdir "$d"' EXIT
cc -O3 -I../lifts -I../carry -fPIC -std=c11 -Wall -Wextra -Werror -fsanitize=undefined -fsanitize-undefined-trap-on-error -shared direct.c -o "$DIRECT"
case "$1" in
  --test) nice -n 15 python3 -B exercise.py;;
  --weights) nice -n 15 python3 -B measure_band.py;;
  *) exit 2;;
esac
