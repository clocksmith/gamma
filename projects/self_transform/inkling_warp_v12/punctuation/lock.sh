#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md start.sh stage.sh lock.sh |sed 's@  @  punctuation/@'
shasum -a 256 run_cue.py intervene.py images.json judge_cue.py
shasum -a 256 ../generation/geometry.json ../generation/functions-run/{*.bin,*.json}| sed 's@  ../generation/@  @'
printf '%s  GENERATION.sha256\n' "$(shasum -a 256 ../generation/LOCK.sha256|cut -d' ' -f1)"
