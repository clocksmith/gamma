#!/bin/bash
set -euo pipefail
src=$STUDY/inkling_warp_v11
bash "$src/query17/stage.sh"
mv LOCK.sha256 QUERY.sha256
cp "$src"/split17/{joint.py,run_joint.py,score_joint.py,test_joint.py,LOCK.sha256} .
mkdir split
cp "$src"/split17/{PLAN.md,start.sh,lock.sh,stage.sh} split/
