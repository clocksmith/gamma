#!/bin/bash
set -euo pipefail
v=$STUDY/inkling_warp_v11
p=$v/phase_transfer
home_score=$v/phase_head/verdict.json
python3 -B "$p/eligible.py" "$home_score" |cmp - "$p/eligibility.json"
bash "$v/phase_head/stage.sh"
mv LOCK.sha256 PT.sha256
(cd "$v/phase_head";python3 -B compare_logger.py | cmp - agreement.json)
cp "$v"/phase_head/agreement.json .
sed "s/emit('final',sha=post,seconds=time.monotonic()-begin,main=name,/emit('final',sha=post,seconds=time.monotonic()-begin,main=frozen['main'],/" deploy_turns.py >deploy_labeled.py
mkdir household
cp "$p"/{PLAN.md,SOURCE.md,TIMING.md,REPLAY.md,stage.sh,start.sh,lock.sh} household/
cp "$p"/{PANEL.json,eligibility.json,draw.py,home.py,eligible.py,public_input.py,alternatives.py,direct.c,timing.py,comparisons.py,test_transfer.py,judge.py,test_stats.py,LOCK.sha256} .
cp "$v"/fold/foldcode.py .
cp "$home_score" calibration-score.json
