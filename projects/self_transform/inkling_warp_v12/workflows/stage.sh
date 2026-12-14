#!/bin/bash
set -euo pipefail
: "$STUDY"
src=$STUDY/inkling_warp_v12/workflows
test -f GENERATION.sha256
mkdir workflows
cp "$src"/{PLAN.md,FIT.md,start.sh,stage.sh,lock.sh} workflows/
cp "$src"/{policies.json,symbolic.json,check_policy.py,policy_data.py,policy_rules.py,scenes.py,run_policy.py,grade_policy.py,test_policy.py} .
cp "$src"/LOCK.sha256 POLICIES.sha256
shasum -a 256 -c POLICIES.sha256
