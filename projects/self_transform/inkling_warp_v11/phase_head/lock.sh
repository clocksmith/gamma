#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stage.sh start.sh lock.sh|sed 's@  @  pt/@'
shasum -a 256 boundary.json turns.py actor.py native.c build.sh train_turns.py deploy_turns.py witness.py audit_head_turns.py smoke.py test_native.py test_fit.py
(cd ../phase_shell;shasum -a 256 carrier.c carrier.py shell.py)
(cd ../fold;shasum -a 256 initial.json)
printf '%s  HEAD.sha256\n' "$(shasum -a 256 ../bithead/LOCK.sha256|cut -d' ' -f1)"
(cd ..;shasum -a 256 {bithead,route}/{trace.jsonl,runs/predictions.jsonl} bithead/{runs/locked.json,panel.json,roster.json} route/initial.json)|sed 's@  @  reference/@'
