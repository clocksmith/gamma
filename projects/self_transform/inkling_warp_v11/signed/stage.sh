#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
bash "$src/duel/stage.sh"
# Preserve every control dependency at the pinned version, including the names
# of the original training scripts. Verify the whole duel lock in this directory.
mv LOCK.sha256 TRAIN.sha256
cp "$src"/signed/{DESIGN.md,checks.md,lattice.py,direct.py,experiment.py,check_integer.py,fixture.py,fixture.json,score_signed.py,test_signed.py,test_direct.py,test_lattice.py,retain.json,LOCK.sha256} .
mkdir integer
cp "$src"/signed/{stage.sh,start.sh,lock.sh,reference.sh} integer/
