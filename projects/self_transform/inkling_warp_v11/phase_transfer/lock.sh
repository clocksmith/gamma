#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md SOURCE.md TIMING.md REPLAY.md stage.sh start.sh lock.sh |sed 's@  @  household/@'
shasum -a 256 PANEL.json eligibility.json draw.py home.py eligible.py public_input.py alternatives.py direct.c timing.py comparisons.py test_transfer.py judge.py test_stats.py
(cd ../fold;shasum -a 256 foldcode.py)
printf '%s  PT.sha256\n' "$(shasum -a 256 ../phase_head/LOCK.sha256|cut -d' ' -f1)"
printf '%s  calibration-score.json\n' "$(shasum -a 256 ../phase_head/verdict.json|cut -d' ' -f1)"
head -1 ../phase_head/DERIVED.sha256
shasum -a 256 ../phase_head/agreement.json|sed 's/  ..\/phase_head\//  /'
