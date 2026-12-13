#!/bin/bash
# On the CPU host, start inside an empty disposable directory.
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
: "${MODEL:?absolute path to pinned Inkling weights}"
test -z "$(ls -A)"
src="$STUDY/inkling_warp_v11"
cp "$src"/{prepare.sh,upstream.sha256,score.py,test_score.py,coverage.py,lexical.py} .
cp "$src"/binding/{make.py,screen.py,audit.py,role.py,LOCK.sha256,SEALED.sha256,PLAN.md,data.json,layout.json,coverage.json,balance.json,start.sh} .
cp -R "$src/binding/prose" .
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
cp "$STUDY"/inkling_warp_v10/{SOURCE.sha256,*.f32,train.json,prompts.json,run.py,build.py,map.py} .
bash start.sh
python3 -B score.py data.json margins.jsonl >verdict.json
python3 -B lexical.py >text.jsonl
python3 -B role.py >role.jsonl
