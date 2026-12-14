#!/bin/bash
set -euo pipefail
shasum -a 256 turn_session.py turn_score.py turns.json choices.json test_turn.py
shasum -a 256 PLAN.md choices.py stage.sh start.sh lock.sh |sed 's@  @  turn/@'
(cd ../complex_lora;shasum -a 256 complex_map.py train_functions.py fit_real.py matrix.py compare_cx.py)
printf '%s  PUBLIC.sha256\n' "$(shasum -a 256 ../peft_live/LOCK.sha256|cut -d' ' -f1)"
