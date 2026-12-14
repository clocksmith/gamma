#!/bin/bash
set -euo pipefail
src=$STUDY/inkling_warp_v11
bash "$src/bithead/stage.sh"
mv LOCK.sha256 READOUT.sha256
mkdir fq
cp "$src"/route/{stage.sh,start.sh,lock.sh,PLAN.md,PLAN.sha256,PUBLIC.md} fq/
cp "$src"/fold/{foldcode.py,initial.json} .
cp "$src"/route/{finite_fit.py,deploy.py,live.py,joint_score.py,audit_transfer.py,test_route.py,test_joint.py,smoke_transfer.py,LOCK.sha256} .
