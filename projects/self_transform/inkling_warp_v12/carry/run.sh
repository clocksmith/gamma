#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo "[run-contract] run_name=iw12-carry pairs_input_spec=../response/domain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../stress,../range,../generation/functions-run device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train" >&2
bash lock.sh|cmp - LOCK.sha256
shasum -a 256 -c LOCK.sha256 >/dev/null
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=$PWD:$PWD/../range:$PWD/../stress:$PWD/../residues:$PWD/../inference:$PWD/../gqa_cpu:$PWD/../response:$PWD/../generation:$PWD/../lifts:$PWD/../siblings:$PWD/../packed_cpu:$PWD/../learn:$PWD/../turns:$PWD/../../inkling_warp_v11/peft_live:$PWD/../../inkling_warp_v11/peft_check:$PWD/../../inkling_warp_v11/duel
images=$(mktemp -d)
export CARRY=$images/lib.so
trap 'if test -e "$CARRY";then unlink "$CARRY";fi;rmdir "$images"' EXIT
cc -O3 -I../lifts -fPIC -std=c11 -Wall -Wextra -Werror -fsanitize=undefined -fsanitize-undefined-trap-on-error -shared carry.c -o "$CARRY"
case "$1" in
  --scalar) nice -n 15 python3 -B labels.py;;
  --stress) nice -n 15 python3 -B shake.py;;
  --weights) nice -n 15 python3 -B compare.py;;
  *) exit 2;;
esac
