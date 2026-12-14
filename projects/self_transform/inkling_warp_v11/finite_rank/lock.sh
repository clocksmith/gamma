#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PLAN.sha256 stage.sh start.sh lock.sh interpolate.py assess.py test_finite.py
(cd ../fold;shasum -a 256 foldcode.py calibrate.py bound.py independent.py)
(cd ../decision_rank;shasum -a 256 upper.py check_rank.py)
