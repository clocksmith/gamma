#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
src="$STUDY/inkling_warp_v11"
bash "$src/coupling/stage.sh"
mv LOCK.sha256 CS.sha256
cp "$src"/tangent/{finite.py,effects.py,probe.py,adjudicate.py,minor_check.py,test_tangent.py,smoke_tangent.py,inputs.py,LOCK.sha256} .
mkdir argument
cp "$src"/tangent/{PLAN.md,FROZEN.sha256,stage.sh,start.sh,lock.sh} argument/
cp "$src/extent/independent.json" .
python3 -B inputs.py panels.json >fitting.json
