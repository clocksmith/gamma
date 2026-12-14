#!/bin/bash
set -euo pipefail
bash path_lock.sh |cmp - PATHS.sha256
shasum -a 256 PATHS.sha256 trial.py only_active.py test_clean.py joint_grade.py selection.json learned/{generators.bin,train.json} lock.sh
shasum -a 256 ../peft_live/receipts/start.json ../native_gauge/measured/projections.json
