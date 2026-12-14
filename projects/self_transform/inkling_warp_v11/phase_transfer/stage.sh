#!/bin/bash
set -euo pipefail
v=$STUDY/inkling_warp_v11
p=$v/phase_transfer
home_score=$v/phase_head/verdict.json
python3 -B "$p/eligible.py" "$home_score" |cmp - "$p/eligibility.json"
bash "$v/phase_head/stage.sh"
mv LOCK.sha256 PT.sha256
mkdir household
cp "$p"/{PLAN.md,SOURCE.md,TIMING.md,stage.sh,start.sh,lock.sh} household/
cp "$p"/{PANEL.json,eligibility.json,draw.py,home.py,eligible.py,public_input.py,alternatives.py,direct.c,timing.py,comparisons.py,test_transfer.py,judge.py,test_stats.py,LOCK.sha256} .
cp "$v"/fold/foldcode.py .
cp "$home_score" calibration-score.json
