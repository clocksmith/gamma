#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src="$STUDY/inkling_warp_v11"
bash "$src/signed/stage.sh"
mv LOCK.sha256 INTEGER.sha256
cp "$src"/coupling/{fit_step.py,pair_map.py,train_five.py,window.py,trace_check.py,decision_check.py,test_*.py,smoke_fit.py,smoke_pipe.py,LOCK.sha256} .
mkdir cs
cp "$src"/coupling/{PLAN.md,PLAN.sha256,stage.sh,start.sh,lock.sh} cs/
