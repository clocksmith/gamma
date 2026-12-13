#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src="$STUDY/inkling_warp_v11"
bash "$src/coupling/stage.sh"
mv LOCK.sha256 CS.sha256
mkdir query
cp "$src"/query/{stage.sh,start.sh,lock.sh} query/
cp "$src"/query/{qr.py,reference.py,check_query.py,pin.sh,PIN_CODE.sha256,test_query.py,pins.json,pin.txt,query*.py,test_query_score.py,smoke_query.py,LOCK.sha256} .
cp "$src"/query/{PLAN.md,PLAN.sha256} query/
