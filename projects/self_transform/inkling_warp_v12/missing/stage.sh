#!/bin/bash
set -euo pipefail
: "$STUDY"
src=$STUDY/inkling_warp_v12/missing
test -f DECISIONS.sha256
mkdir -p missing
cp "$src"/{PLAN.md,CASES.sha256,stage.sh,start.sh,lock.sh,vale_packet.py,vale_fit.py,vale_move.py,fit_vale.py,audit_fit.py,test_vale.py} missing/
cp "$src"/LOCK.sha256 MISSING.sha256
shasum -a 256 -c MISSING.sha256
