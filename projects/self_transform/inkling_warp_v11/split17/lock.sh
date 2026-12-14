#!/bin/bash
set -euo pipefail
shasum -a 256 joint.py run_joint.py score_joint.py test_joint.py
shasum -a 256 PLAN.md stage.sh start.sh lock.sh |sed 's@  @  split/@'
printf '%s  QUERY.sha256\n' "$(shasum -a 256 ../query17/LOCK.sha256|cut -d' ' -f1)"
