#!/bin/bash
# Stage the declared inputs into a new directory. No experiments or model calls.
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
cp "$src"/offset/{*.py,LOCK.sha256,PLAN.md,start.sh,stage.sh,lock.sh} .
cp "$src"/{prepare.sh,upstream.sha256,recurrent/solver.py,revisit/fit.py,attribution/independent.py,score.py} .
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
cp "$STUDY"/inkling_warp_v10/{SOURCE.sha256,*.f32,train.json,prompts.json,run.py,build.py,map.py,validation.json,predictions.jsonl} .
for f in fits results trace;do cp "$src/revisit/$f.jsonl" "reference_$f.jsonl";done
cp "$src"/offset/comparison.sha256 .
