#!/bin/bash
# Execute only from an empty, disposable scratch directory on the CPU host.
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
: "${MODEL:?absolute path to pinned Inkling weights}"
test -z "$(ls -A)"
src="$STUDY/inkling_warp_v11"
cp "$src"/{*.py,*.sh,*.sha256,PLAN.md,data.json,layout.json,coverage.json} .
cp -R "$src/prose" .
for d in archive facts recurrent;do
    mkdir "$d"
    cp "$src/$d"/{*.py,*.sh,*.sha256,*.md} "$d/"
done
cp "$src"/facts/{inputs.json,layout.json} facts/
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
cp "$STUDY"/inkling_warp_v10/{SOURCE.sha256,*.f32,train.json,prompts.json,run.py,build.py,map.py} .
bash archive/check.sh
bash start.sh
python3 -B score.py data.json margins.jsonl >verdict.json
bash recurrent/check.sh
bash facts/start.sh
python3 -B judge_facts.py data.json margins.jsonl facts/margins.jsonl >facts/verdict.json
python3 -B facts/ledger.py >facts/cost.json
