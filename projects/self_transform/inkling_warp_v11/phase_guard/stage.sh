#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute self_transform path}"
test -z "$(ls -A)"
src="$STUDY/inkling_warp_v11"
bash "$src/query/stage.sh"
mv LOCK.sha256 QUERY.sha256
mkdir guard
cp "$src"/phase_guard/{PLAN.md,PROOF.md,additional.json,FROZEN.sha256,start.sh,stage.sh,lock.sh} guard/
cp "$src"/phase_guard/{turn_guard.py,guard*.py,smoke_guard.py,test_grid.py,test_turn.py,test_decide.py,LOCK.sha256} .
