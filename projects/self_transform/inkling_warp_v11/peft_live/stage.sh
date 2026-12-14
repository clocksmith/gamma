#!/bin/bash
set -euo pipefail
test -n "$STUDY"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
bash "$src/duel/stage.sh"
mv LOCK.sha256 TRAIN.sha256
cp "$src"/signed/retain.json .
cp "$src"/peft_check/{compare.py,pins.json,results.json} .
cp "$src"/peft_live/{public_data.py,peft_grid.py,peft_session.py,peft_score.py,test_peft.py,spectrum.py,LOCK.sha256} .
mkdir packet
cp "$src"/peft_live/{stage.sh,start.sh,lock.sh,PLAN.md} packet/
