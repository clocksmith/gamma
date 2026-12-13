#!/bin/bash
set -euo pipefail
test -d "$STUDY/inkling_warp_v11"
test -z "$(ls -A)"
src=$STUDY/inkling_warp_v11
cp "$src"/bithead/{panel.py,panel.json,source.py,excluded.json,roster.json,SOURCE.md,PANEL.sha256,PLAN.md,METHOD.md} .
cp "$src"/bithead/{bitcode.py,learn.py,choose.py,controls.py,bench.py,layout_head.py,extract.py,switches.py} .
cp "$src"/bithead/{route_score.py,test_routes.py,smoke_head.py,smoke_choose.py,test_bitcode.py,audit_head.py} .
cp "$src"/bithead/{layout.json,retain.json,start.sh,stage.sh,lock.sh,LOCK.sha256} .
cp "$src"/{prepare.sh,upstream.sha256} .
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
cp "$STUDY"/inkling_warp_v10/{SOURCE.sha256,*.f32,train.json,prompts.json,run.py,build.py,map.py} .
