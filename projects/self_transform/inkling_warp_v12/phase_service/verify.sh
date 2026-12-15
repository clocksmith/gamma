#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=$PWD/../slot_calls
shasum -a 256 -c LIVE.sha256 >/dev/null
shasum -a 256 -c GRADE.sha256 >/dev/null
nice -n 15 python3 -B test_auditor.py
if test -s audit.json;then
    nice -n 15 python3 -B audit_phase.py|cmp - audit.json
fi
