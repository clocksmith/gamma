#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stage.sh start.sh lock.sh |sed 's@  @  policy_edits/@'
shasum -a 256 enact.py test_enact.py audit_enact.py score_enact.py
shasum -a 256 ../workflows/{policy_audit.py,policies-verdict.json} ../generation/audit_functions.py|sed -E 's@  ../(generation|workflows)/@  @'
printf '%s  POLICIES.sha256\n' "$(shasum -a 256 ../workflows/LOCK.sha256|cut -d' ' -f1)"
