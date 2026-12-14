#!/bin/bash
set -euo pipefail
src=$STUDY/inkling_warp_v11
bash "$src/complex_turn/stage.sh"
mv LOCK.sha256 TURN.sha256
cp "$src"/phase_response/{capture.py,test_capture.py,check_capture.py,identity.json,identity.py,CAPTURE.sha256} .
mkdir taps
cp "$src"/phase_response/{ACQUISITION.md,capture_lock.sh,capture_stage.sh,capture_start.sh} taps/
