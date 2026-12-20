#!/usr/bin/env bash
# Same environment as locate.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}"
: "${LANG_FILES:?}"
sha256sum -c --quiet LOCATE.sha256 CODA.sha256 PAIRS.sha256
mkdir ../locate05
rc=0
nice -n 12 "$PYTHON_BIN" -Bu locate_pairs.py ../locate05 > ../locate05/events.jsonl 2> ../locate05/log || rc=$?
printf '%s\n' "$rc" > ../locate05/status
exit "$rc"
