#!/bin/bash
set -euo pipefail
shasum -a 256 public_data.py peft_grid.py peft_session.py peft_score.py test_peft.py spectrum.py
shasum -a 256 PLAN.md stage.sh start.sh lock.sh | sed 's@  @  packet/@'
(cd ../signed;shasum -a 256 retain.json)
(cd ../peft_check;shasum -a 256 compare.py pins.json results.json)
printf '%s  TRAIN.sha256\n' "$(shasum -a 256 ../duel/LOCK.sha256|cut -d' ' -f1)"
