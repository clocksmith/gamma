#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md CASES.sha256 stage.sh start.sh lock.sh vale_packet.py vale_fit.py vale_move.py fit_vale.py audit_fit.py test_vale.py |sed 's@  @  missing/@'
printf '%s  DECISIONS.sha256\n' "$(shasum -a 256 ../decisions/LOCK.sha256 |cut -d' ' -f1)"
