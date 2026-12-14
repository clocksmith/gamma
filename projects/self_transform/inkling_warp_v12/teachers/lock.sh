#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md INPUT.md stage.sh start.sh lock.sh |sed 's@  @  teachers/@'
shasum -a 256 panel12.json measure.py judge12.py corpus.py test12.py
printf '%s  PUBLIC.sha256\n' "$(shasum -a 256 ../../inkling_warp_v11/peft_live/LOCK.sha256|cut -d' ' -f1)"
