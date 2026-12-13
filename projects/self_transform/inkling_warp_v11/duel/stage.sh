#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
(cd "$src/duel";PYTHONPATH=.. python3 -B prepare_inputs.py)
mkdir recurrent
cp "$src"/duel/{*.py,*.sh,LOCK.sha256,PLAN.md,manifest.json,panels.json,layout.json,controls.jsonl} .
cp "$src"/{prepare.sh,upstream.sha256} .
cp "$src"/recurrent/{solver.py,cache.py} recurrent/
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
cp "$STUDY"/inkling_warp_v10/{SOURCE.sha256,*.f32,train.json,prompts.json,run.py,build.py,map.py} .
