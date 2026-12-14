#!/bin/bash
set -euo pipefail
test -n "$STUDY"
: "$BANK"
bash "$STUDY/inkling_warp_v11/peft_live/stage.sh"
mv LOCK.sha256 PUBLIC.sha256
src=$STUDY/inkling_warp_v12
mkdir service bank
cp "$BANK/train.csv" bank/
cp "$src"/service/{stage.sh,start.sh,lock.sh,PLAN.md,TRAIN.md} service/
cp "$src"/service/{LOCK.sha256,source12.py,manifest12.json,protocol12.py,live12.py,fit12.py,judge_service.py,check12.py} .
cp "$src"/teachers/{measure.py,corpus.py} .
cp "$src"/lifts/{pair.c,cycle.inc,program12.py} .
cp "$src"/learn/{derivative.py,backprop.py,factor12.py} .
shasum -a 256 -c LOCK.sha256
