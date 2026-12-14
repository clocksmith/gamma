#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PLAN.sha256 PROOF.md stage.sh start.sh lock.sh upper.py lower.py check_rank.py test_rank.py inverse.u16 upper.json
(cd ../fold;shasum -a 256 foldcode.py calibrate.py bound.py independent.py)
