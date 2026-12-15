#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=$PWD/../slot_calls:$PWD/../phase_service
for file in PLAN AMENDMENT LIVE GRADE;do shasum -a 256 -c "$file.sha256" >/dev/null;done
bash -n launch.sh
nice -n 15 python3 -B test_bursts.py
if test -s admission.json;then
    python3 -B admit.py|cmp - admission.json
fi
if test -s audit.json;then
    test -s admission.json
    nice -n 15 python3 -B audit_bursts.py|cmp - audit.json
fi
