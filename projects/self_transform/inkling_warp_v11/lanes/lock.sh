#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PLAN.sha256 stage.sh start.sh lock.sh rows.c resident_rows.py contract.py target.py measure.py judge_lanes.py test_rows.py
(cd ../fold;shasum -a 256 foldcode.py calibrate.py bound.py)
