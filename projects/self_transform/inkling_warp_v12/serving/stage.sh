#!/bin/bash
set -euo pipefail
: "$STUDY"
test -f CONTRAST.sha256
src=$STUDY/inkling_warp_v12/serving
mkdir serving
cp "$src"/{PLAN.md,stage.sh,start.sh,lock.sh} serving/
cp "$src"/{serve12.py,order12.py,judge_live.py,check_live.py} .
cp "$src"/../packed_cpu/{checked.py,vector.c} .
cp "$src"/LOCK.sha256 SERVING.sha256
shasum -a 256 -c SERVING.sha256
