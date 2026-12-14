#!/bin/bash
set -euo pipefail
src=$STUDY/inkling_warp_v11
bash "$src/peft_live/stage.sh"
mv LOCK.sha256 PUBLIC.sha256
cp "$src"/complex_lora/{complex_map.py,train_functions.py,fit_real.py} .
cp "$src"/complex_budget/{budget_map.py,fit_budget.py,books.py,alphabet.bin} .
cp "$src"/radius/{matrix.py,measure.py,radial.py} .
cp "$src"/loop_decision/{loop_inputs.py,loop_judge.py,loop_live.py,loop_program.py,test_loop.py,test_grid.py} .
cp "$src"/loop_decision/{base.json,transcripts.json,worlds.json,input.json,prior.json,LOCK.sha256} .
mkdir paired
cp "$src"/loop_decision/{PLAN.md,lock.sh,stage.sh,start.sh} paired/
