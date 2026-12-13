#!/bin/bash
# Run in an empty directory. Reuse only the archived factual validation margins.
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
: "${MODEL:?path to verified checkpoint}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
cp "$src"/{*.py,*.sh,*.sha256,PLAN.md,data.json,layout.json,coverage.json} .
cp -R "$src/prose" .
mkdir facts confidence ceilings
cp "$src"/facts/{infer.py,inputs.json,layout.json,lock.sha256,PLAN.md,precision.py,questions.py,start.sh,margins.jsonl,trace.jsonl} facts/
cp "$src"/ceilings/bounds.json ceilings/
cp "$src"/confidence/{*.py,PLAN.md,lock.sha256,layout.json,inputs.json,start.sh} confidence/
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
cp "$STUDY"/inkling_warp_v10/{SOURCE.sha256,*.f32,train.json,prompts.json,run.py,build.py,map.py} .
bash confidence/start.sh
