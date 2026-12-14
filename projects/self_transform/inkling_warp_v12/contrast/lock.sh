#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stage.sh start.sh lock.sh|sed 's@  @  contrast/@'
shasum -a 256 center12.py joint12.py second12.py judge_center.py check12x.py center_trial.py judge_retarget.py
printf '%s  TRIAL.sha256\n' "$(shasum -a 256 ../trial/LOCK.sha256|cut -d' ' -f1)"
