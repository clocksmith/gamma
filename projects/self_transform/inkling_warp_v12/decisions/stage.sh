#!/bin/bash
set -euo pipefail
: "$STUDY"
src=$STUDY/inkling_warp_v12
test -f POLICIES.sha256
mkdir decisions
cp "$src"/decisions/{PLAN.md,start.sh,stage.sh,lock.sh} decisions/
cp "$src"/decisions/{decision_loss.py,run_decisions.py,test_decisions.py,audit_decisions.py,score_decisions.py,trie.json} "$src"/workflows/{policy_audit.py,partitions.py,policies-verdict.json} "$src"/generation/audit_functions.py .
cp "$src"/decisions/LOCK.sha256 DECISIONS.sha256
shasum -a 256 -c DECISIONS.sha256
