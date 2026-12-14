#!/bin/bash
set -euo pipefail
shasum -a 256 full_live.py select_live.py live_grade.py live_inverse.py live_storage.py test_live.py retention.json
shasum -a 256 PLAN.md lock.sh stage.sh start.sh |sed 's@  @  active/@'
(cd ..;shasum -a 256 native/promoted.h native_phase/cells.c native_joint/paths.c native_joint/strip.c)
(cd ../native_phase;shasum -a 256 audit.py choices.py native.py)
(cd ../native_gauge;shasum -a 256 runtime.py project.py axes.py)
(cd ../native_joint;shasum -a 256 joint.py storage.py trial.py fit_paths.py test_storage.py learned/generators.bin)
printf '%s  LOOP.sha256\n' "$(shasum -a 256 ../loop_decision/LOCK.sha256|cut -d' ' -f1)"
if [[ "${SYNTHETIC:-0}" != 1 ]];then shasum -a 256 eligible.json;fi
