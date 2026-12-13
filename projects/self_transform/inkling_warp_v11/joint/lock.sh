#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md ablate.py start.sh stage.sh lock.sh score_joint.py test_joint.py test_run.py interaction.py
(cd ..;shasum -a 256 prepare.sh upstream.sha256)
(cd ../../inkling_warp_v10;shasum -a 256 validation.json predictions.jsonl)
