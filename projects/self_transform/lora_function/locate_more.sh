#!/usr/bin/env bash
# Same environment as locate.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}"
unset LANG_FILES
sha256sum -c --quiet LOCATE.sha256 MORE.sha256
mkdir ../locate02
rc=0
nice -n 12 "$PYTHON_BIN" -Bu locate_more.py ../locate02 ../bundle.so > ../locate02/events.jsonl 2> ../locate02/log || rc=$?
printf '%s\n' "$rc" > ../locate02/status
exit "$rc"
