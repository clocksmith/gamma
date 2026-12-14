#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute directory of projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
cp "$src"/fold/{foldcode,calibrate,bound,independent}.py .
cp "$src"/decision_rank/{PLAN.md,PLAN.sha256,PROOF.md,LOCK.sha256,stage.sh,start.sh,lock.sh,upper.py,lower.py,check_rank.py,test_rank.py,inverse.u16,upper.json} .
