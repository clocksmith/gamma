#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stage.sh start.sh lock.sh |sed 's@  @  decisions/@'
shasum -a 256 decision_loss.py run_decisions.py test_decisions.py score_decisions.py audit_decisions.py trie.json
shasum -a 256 ../workflows/{partitions.py,policy_audit.py,policies-verdict.json} ../generation/audit_functions.py|sed -E 's@  ../(generation|workflows)/@  @'
printf '%s  POLICIES.sha256\n' "$(shasum -a 256 ../workflows/LOCK.sha256|cut -d' ' -f1)"
