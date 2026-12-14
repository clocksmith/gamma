#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
cp "$src"/permit/{*.py,*.sh,PLAN.md,LOCK.sha256,geometry.json,data.json,layout.json,notes.txt} .
cp "$src"/binding/{role.py,screen.py} .
cp "$src"/{prepare.sh,upstream.sha256,score.py,lexical.py} .
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
cp "$STUDY"/inkling_warp_v10/{SOURCE.sha256,*.f32,train.json,prompts.json,run.py,build.py,map.py} .
