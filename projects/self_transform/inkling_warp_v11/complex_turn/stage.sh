#!/bin/bash
set -euo pipefail
src=$STUDY/inkling_warp_v11
bash "$src/peft_live/stage.sh"
mv LOCK.sha256 PUBLIC.sha256
cp "$src"/complex_lora/{complex_map.py,train_functions.py,fit_real.py,matrix.py,compare_cx.py} .
cp "$src"/complex_turn/{turn_session.py,turn_score.py,turns.json,test_turn.py,choices.json,LOCK.sha256} .
mkdir turn
cp "$src"/complex_turn/{PLAN.md,lock.sh,stage.sh,start.sh,choices.py} turn/
