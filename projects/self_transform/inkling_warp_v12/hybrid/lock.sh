#!/bin/bash
set -euo pipefail
shasum -a 256 start.sh lock.sh stage.sh |sed 's@  @  hybrid/@'
shasum -a 256 deployed.py judge_hybrid.py SHAPE.sha256
shasum -a 256 ../generation/audit_functions.py|sed 's@  ../generation/@  @'
printf '%s  GENERATION.sha256\n' "$(shasum -a 256 ../generation/LOCK.sha256|cut -d' ' -f1)"
