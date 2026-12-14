#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
: "${DATA:?directory containing he.gz and qb.zip}"
bash "$STUDY/inkling_warp_v11/peft_live/stage.sh"
mv LOCK.sha256 PUBLIC.sha256
src=$STUDY/inkling_warp_v12/teachers
mkdir teachers data
cp "$DATA"/{he.gz,qb.zip} data/
cp "$src"/{PLAN.md,INPUT.md,stage.sh,start.sh,lock.sh} teachers/
cp "$src"/{panel12.json,measure.py,judge12.py,corpus.py,test12.py,LOCK.sha256} .
