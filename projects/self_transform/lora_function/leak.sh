#!/usr/bin/env bash
# leak.sh OUTPUT FOLD_RUN. Same environment as locate.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}"
sha256sum -c --quiet LEAK.sha256
mkdir "$1"
rc=0
nice -n 12 "$PYTHON_BIN" -Bu leak.py "$@" > "$1/events.jsonl" 2> "$1/log" || rc=$?
printf '%s\n' "$rc" > "$1/status"
exit "$rc"
