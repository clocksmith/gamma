#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
: "${PUBLIC:?folder with the two pinned text files}"
bash "$STUDY/inkling_warp_v12/teachers/stage.sh"
mv LOCK.sha256 QUALIFY.sha256
mkdir turns public
cp "$PUBLIC"/{template.txt,antiloop.txt} public/
cp "$STUDY"/inkling_warp_v11/antiloop_generation/generation.py .
src="$STUDY/inkling_warp_v12/turns"
cp "$src"/{play.py,incremental.py,redact.py,read_cases.py,selected.json,judgekeys.json,audit_turns.py,check_cache.py,test_turns.py,LOCK.sha256} .
cp "$src"/{PLAN.md,DETAILS.md,stage.sh,start.sh,lock.sh} turns/
