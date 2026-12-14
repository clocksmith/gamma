#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stage.sh start.sh lock.sh|sed 's@  @  trial/@'
shasum -a 256 trial12.py check_trial.py audit_trial.py
printf '%s  LOCK.sha256\n' "$(shasum -a 256 ../service/LOCK.sha256|cut -d' ' -f1)"
