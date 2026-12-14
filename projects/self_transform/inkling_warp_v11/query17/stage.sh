#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
bash "$src/duel/stage.sh"
mv LOCK.sha256 TRAIN.sha256
cp "$src"/signed/{lattice.py,direct.py,retain.json} .
cp "$src"/query/smoke_query.py fixture_23.py
cp "$src"/query17/{DESIGN.md,q17_*.py,test_q17.py,LOCK.sha256} .
mkdir intervention
cp "$src"/query17/{stage.sh,start.sh,lock.sh} intervention/
