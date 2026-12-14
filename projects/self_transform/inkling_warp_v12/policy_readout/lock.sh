#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stage.sh start.sh lock.sh |sed 's@  @  policy_readout/@'
shasum -a 256 outside.py run_outside.py test_outside.py audit_outside.py outside-layout.json
shasum -a 256 ../workflows/policy_audit.py ../generation/audit_functions.py|sed -E 's@  ../(generation|workflows)/@  @'
printf '%s  POLICIES.sha256\n' "$(shasum -a 256 ../workflows/LOCK.sha256|cut -d' ' -f1)"
