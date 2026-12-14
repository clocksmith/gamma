#!/bin/bash
set -euo pipefail
: "$STUDY" "$YANG"
test -f TRAIN.sha256
src=$STUDY/inkling_warp_v12/languages
mkdir languages
cp "$src"/{PLAN.md,INVENTORY.md,stage.sh,start.sh,lock.sh} languages/
cp "$src"/{lang_inputs.py,play_language.py,full_lora.py,reader12.py,check_routed.py,routed.c,cases_lang.json,inventory.json,languages.json} .
cp "$src"/../turns/{incremental,read_cases}.py .
cp "$src"/LOCK.sha256 LANGUAGE.sha256
cp "$YANG" yang-development.jsonl
shasum -a 256 -c LANGUAGE.sha256
