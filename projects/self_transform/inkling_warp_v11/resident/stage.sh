#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
bash "$src/duel/stage.sh"
mv LOCK.sha256 TRAIN.sha256
cp "$src"/signed/{lattice.py,retain.json} .
cp "$src"/field_check/independent_fields.py .
cp "$src"/resident/{*.py,LOCK.sha256,tile.c,schedule.json} .
mkdir in_place
cp "$src"/resident/{stage.sh,start.sh,lock.sh,PLAN.md} in_place/
