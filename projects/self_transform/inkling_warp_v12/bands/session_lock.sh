#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md session_lock.sh direct.c directory.py stage.sh start.sh band_forward.py judge_band.py matrices.jsonl|sed 's@  @  bands/@'
shasum -a 256 ../carry/carry.c|sed 's@  ../carry/@  bands/@'
printf '%s  SPLIT.sha256\n' "$(shasum -a 256 ../split_bits/LOCK.sha256|cut -d' ' -f1)"
