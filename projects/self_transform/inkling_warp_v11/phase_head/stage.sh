#!/bin/bash
set -euo pipefail
src=$STUDY/inkling_warp_v11
bash "$src/bithead/stage.sh"
mv LOCK.sha256 HEAD.sha256
mkdir pt
cp "$src"/phase_head/{PLAN.md,start.sh,stage.sh,lock.sh} pt/
cp "$src"/phase_shell/{carrier.c,carrier.py,shell.py} .
cp "$src"/fold/initial.json .
cp "$src"/phase_head/{boundary.json,turns.py,actor.py,native.c,build.sh,train_turns.py,deploy_turns.py,witness.py,audit_head_turns.py,smoke.py,test_native.py,test_fit.py,LOCK.sha256} .
mkdir reference
for folder in bithead route;do
  mkdir -p "reference/$folder/runs"
  cp "$src/$folder/trace.jsonl" "reference/$folder"
  cp "$src/$folder/runs/predictions.jsonl" "reference/$folder/runs/"
done
cp "$src"/bithead/runs/locked.json reference/bithead/runs/
cp "$src"/bithead/{panel.json,roster.json} reference/bithead/
cp "$src"/route/initial.json reference/route/
