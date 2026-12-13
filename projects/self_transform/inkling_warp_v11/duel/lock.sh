#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stage.sh start.sh lock.sh train.py panel.py prepare_inputs.py precision.py batches.py collect.py check_control.py score_duel.py test_train.py test_duel.py manifest.json panels.json layout.json controls.jsonl
(cd ..;shasum -a 256 prepare.sh upstream.sha256 recurrent/cache.py recurrent/solver.py)
