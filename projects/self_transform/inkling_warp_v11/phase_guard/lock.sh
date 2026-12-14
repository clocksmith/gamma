#!/bin/bash
set -euo pipefail
shasum -a 256 turn_guard.py guard_grid.py guard_probes.py guard_judge.py smoke_guard.py test_turn.py test_grid.py test_decide.py
shasum -a 256 PLAN.md PROOF.md additional.json FROZEN.sha256 start.sh lock.sh stage.sh|sed 's@  @  guard/@'
printf '%s  QUERY.sha256\n' "$(shasum -a 256 ../query/LOCK.sha256|cut -d' ' -f1)"
