#!/usr/bin/env bash
# Same environment as locate.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}"
: "${LANG_FILES:?}"
sha256sum -c --quiet LOCATE.sha256 CODA.sha256
mkdir ../locate03
rc=0
nice -n 12 "$PYTHON_BIN" -Bu locate_coda.py ../locate03 > ../locate03/events.jsonl 2> ../locate03/log || rc=$?
printf '%s\n' "$rc" > ../locate03/status
exit "$rc"
