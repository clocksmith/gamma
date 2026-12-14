#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md lock.sh start.sh stage.sh paths_forward.py audit_paths.py test_paths.py | sed 's@  @  expert_paths/@'
printf '%s  PRECISION.sha256\n' "$(shasum -a 256 ../precision/LOCK.sha256|cut -d' ' -f1)"
