#!/usr/bin/env bash
# Run from this folder inside the staged ST14 tree. MODEL, IW12_SERVICE and LANG_FILES name local provisioned copies.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}" "${LANG_FILES:?}"
sha256sum -c --quiet LOCATE.sha256
mkdir ../locate01
rc=0
nice -n 12 "$PYTHON_BIN" -Bu locate.py ../locate01 ../bundle.so > ../locate01/events.jsonl 2> ../locate01/log || rc=$?
printf '%s\n' "$rc" > ../locate01/status
