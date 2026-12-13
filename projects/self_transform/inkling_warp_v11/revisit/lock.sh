#!/bin/bash
set -euo pipefail
(shasum -a 256 PLAN.md fit.py start.sh replay.sh score.py test_score.py test_run.py audit.py
 (cd ..;shasum -a 256 prepare.sh upstream.sha256)
 (cd ../recurrent;shasum -a 256 solver.py)
 (cd ../../inkling_warp_v10;shasum -a 256 validation.json predictions.jsonl)
)
