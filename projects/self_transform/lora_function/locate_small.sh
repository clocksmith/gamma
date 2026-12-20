#!/usr/bin/env bash
# Same environment as locate.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}"
: "${LANG_FILES:?}"
sha256sum -c --quiet LOCATE.sha256 CODA.sha256 SMALL.sha256
mkdir ../locate06
rc=0
nice -n 12 "$PYTHON_BIN" -Bu locate_small.py ../locate06 > ../locate06/events.jsonl 2> ../locate06/log || rc=$?
printf '%s\n' "$rc" > ../locate06/status
exit "$rc"
