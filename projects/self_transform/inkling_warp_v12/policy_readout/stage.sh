#!/bin/bash
set -euo pipefail
: "$STUDY"
src=$STUDY/inkling_warp_v12
test -f POLICIES.sha256
mkdir policy_readout
cp "$src"/policy_readout/{PLAN.md,start.sh,stage.sh,lock.sh} policy_readout/
cp "$src"/policy_readout/{outside,run_outside,test_outside,audit_outside}.py "$src"/policy_readout/outside-layout.json .
cp "$src"/workflows/policy_audit.py "$src"/generation/audit_functions.py .
cp "$src"/policy_readout/LOCK.sha256 OUTSIDE.sha256
shasum -a 256 -c OUTSIDE.sha256
