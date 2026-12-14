#!/bin/bash
set -euo pipefail
: "$STUDY"
src=$STUDY/inkling_warp_v12
test -f POLICIES.sha256
mkdir policy_edits
cp "$src"/policy_edits/{PLAN.md,start.sh,stage.sh,lock.sh} policy_edits/
cp "$src"/policy_edits/{enact,test_enact,audit_enact,score_enact}.py "$src"/workflows/{policy_audit.py,policies-verdict.json} "$src"/generation/audit_functions.py .
cp "$src"/policy_edits/LOCK.sha256 ENACT.sha256
shasum -a 256 -c ENACT.sha256
