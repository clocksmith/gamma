#!/bin/bash
set -euo pipefail
: "$STUDY"
src=$STUDY/inkling_warp_v12
test -f LANGUAGE.sha256
mkdir generation
cp "$src"/generation/{PLAN.md,start.sh,stage.sh,lock.sh} generation/
cp "$src"/generation/{functions.json,functions_data.py,stream12.py,target_loss.py,grade_functions.py,learn_seq.py,run_functions.py,test_seq.py} .
cp "$src"/siblings/{compact.py,group_fit.py,group_ops.py,gqa_pair.c} "$src"/lifts/gqa.py .
cp "$src"/languages/{assess.py,translate.py,semantics.py,judge_languages.py} .
cp "$src"/generation/LOCK.sha256 GENERATION.sha256
shasum -a 256 -c GENERATION.sha256
