#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md lock.sh stage.sh start.sh checks.json|sed 's@  @  micro/@'
shasum -a 256 micro_{fit,lowrank,pair}.py test_micro.py run_micro.py judge_micro.py
shasum -a 256 ../generation/{audit_functions.py,functions-run/closing.json,functions-run/initial.json,functions-run/base.json}|sed 's@  ../generation/@  @'
printf '%s  GENERATION.sha256\n' "$(shasum -a 256 ../generation/LOCK.sha256|cut -d' ' -f1)"
