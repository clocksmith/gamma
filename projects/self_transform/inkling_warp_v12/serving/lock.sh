#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stage.sh start.sh lock.sh|sed 's@  @  serving/@'
shasum -a 256 order12.py serve12.py judge_live.py check_live.py
shasum -a 256 ../packed_cpu/{vector.c,checked.py}|sed 's@  ../packed_cpu/@  @'
printf '%s  CONTRAST.sha256\n' "$(shasum -a 256 ../contrast/LOCK.sha256|cut -d' ' -f1)"
