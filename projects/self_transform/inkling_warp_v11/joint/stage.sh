#!/bin/bash
# In a fresh empty working directory.
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
cp "$src"/joint/{*.py,LOCK.sha256,PLAN.md,start.sh,stage.sh,lock.sh} .
cp "$src"/{prepare.sh,upstream.sha256} .
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
cp "$STUDY"/inkling_warp_v10/{SOURCE.sha256,*.f32,train.json,prompts.json,run.py,build.py,map.py,validation.json,predictions.jsonl} .
