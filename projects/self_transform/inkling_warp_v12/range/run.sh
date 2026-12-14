#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo "[run-contract] run_name=iw12-radius pairs_input_spec=../response/domain.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=../stress,../generation/functions-run device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train" >&2
bash lock.sh|cmp - LOCK.sha256
shasum -a 256 -c LOCK.sha256 >/dev/null
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=$PWD:$PWD/../stress:$PWD/../residues:$PWD/../inference:$PWD/../gqa_cpu:$PWD/../response:$PWD/../generation:$PWD/../lifts:$PWD/../siblings:$PWD/../packed_cpu:$PWD/../learn:$PWD/../turns:$PWD/../../inkling_warp_v11/peft_live:$PWD/../../inkling_warp_v11/peft_check:$PWD/../../inkling_warp_v11/duel
IMAGES=$(mktemp -d)
export IMAGES
trap 'for f in "$IMAGES"/{p1.so,p3.so,p7.so,impl.c};do if test -f "$f";then unlink "$f";fi;done;rmdir "$IMAGES"' EXIT
bash build.sh "$IMAGES"
export SMALL=$IMAGES/p7.so
case "$1" in
  --scalar) nice -n 15 python3 -B - <<'CODE'
import cells_range as r
print(r.bounds())
for b in (7,3,1):
    r.choose(b)
    print(r.scalar(b))
CODE
  ;;
  --stress) nice -n 15 python3 -B trials_range.py;;
  --weights) nice -n 15 python3 -B matrices_range.py;;
  *) exit 2;;
esac
