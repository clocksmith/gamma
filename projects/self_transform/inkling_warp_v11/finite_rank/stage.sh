#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute directory of projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
cp "$src"/fold/{foldcode,calibrate,bound,independent}.py .
cp "$src"/decision_rank/{upper,check_rank}.py .
cp "$src"/finite_rank/{PLAN.md,PLAN.sha256,LOCK.sha256,stage.sh,start.sh,lock.sh,interpolate.py,assess.py,test_finite.py} .
