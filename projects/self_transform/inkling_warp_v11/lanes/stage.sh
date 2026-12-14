#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute directory of projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
cp "$src"/fold/{foldcode,calibrate,bound}.py .
cp "$src"/lanes/{PLAN.md,PLAN.sha256,LOCK.sha256,stage.sh,start.sh,lock.sh,rows.c,resident_rows.py,contract.py,target.py,measure.py,judge_lanes.py,test_rows.py} .
