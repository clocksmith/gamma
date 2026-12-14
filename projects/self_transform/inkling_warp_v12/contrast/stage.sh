#!/bin/bash
set -euo pipefail
: "$STUDY"
test -f TRIAL.sha256
src=$STUDY/inkling_warp_v12/contrast
mkdir contrast
cp "$src"/{PLAN.md,stage.sh,start.sh,lock.sh} contrast/
cp "$src"/{center12.py,joint12.py,second12.py,judge_center.py,check12x.py,center_trial.py,judge_retarget.py} .
cp "$src/LOCK.sha256" CONTRAST.sha256
shasum -a 256 -c CONTRAST.sha256
