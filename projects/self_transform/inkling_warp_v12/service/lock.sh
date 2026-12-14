#!/bin/bash
set -euo pipefail
shasum -a 256 stage.sh start.sh lock.sh PLAN.md TRAIN.md|sed 's@  @  service/@'
shasum -a 256 source12.py manifest12.json protocol12.py live12.py fit12.py judge_service.py check12.py
shasum -a 256 ../teachers/{measure.py,corpus.py} ../lifts/{pair.c,cycle.inc,program12.py} \
        ../learn/{derivative.py,backprop.py,factor12.py} |sed -E 's@  ../[a-z]+/@  @'
printf '%s  bank/train.csv\n' "$(python3 -B -c "import source12;print(source12.PINS['train.csv'])")"
printf '%s  PUBLIC.sha256\n' "$(shasum -a 256 ../../inkling_warp_v11/peft_live/LOCK.sha256|cut -d' ' -f1)"
