#!/bin/bash
set -euo pipefail
: "${STUDY:?full path to projects/self_transform}"
src=$STUDY/inkling_warp_v11
bash "$src/loop_decision/stage.sh"
mv LOCK.sha256 LOOP.sha256
mkdir native native_phase native_joint learned active
cp "$src"/native/promoted.h native/
cp "$src"/native_phase/cells.c native_phase/
cp "$src"/native_phase/{audit.py,choices.py,native.py} .
cp "$src"/native_gauge/{runtime.py,project.py,axes.py} .
cp "$src"/native_joint/{paths.c,strip.c} native_joint/
cp "$src"/native_joint/{joint.py,storage.py,trial.py,fit_paths.py,test_storage.py} .
cp "$src"/native_joint/learned/generators.bin learned/
cp "$src"/native_live/{full_live.py,select_live.py,live_grade.py,live_inverse.py,live_storage.py,test_live.py,retention.json} .
cp "$src"/native_live/{PLAN.md,lock.sh,stage.sh,start.sh} active/
if [[ "${SYNTHETIC:-0}" == 1 ]];then exit 0;fi
cp "$src"/native_live/{eligible.json,LOCK.sha256} .
