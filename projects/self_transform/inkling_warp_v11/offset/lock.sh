#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md start.sh stage.sh lock.sh train_offset.py objective.py qualify.py score_offset.py test_{objective,trigger,train,offset}.py
(cd ..;shasum -a 256 prepare.sh upstream.sha256 score.py)
(cd ../recurrent;shasum -a 256 solver.py)
(cd ../revisit;shasum -a 256 fit.py)
(cd ../attribution;shasum -a 256 independent.py)
(cd ../../inkling_warp_v10;shasum -a 256 validation.json predictions.jsonl)
