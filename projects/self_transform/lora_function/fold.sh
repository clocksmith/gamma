#!/usr/bin/env bash
# fold.sh OUTPUT [--smoke]. Same environment as locate.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}"
sha256sum -c --quiet FOLD.sha256
mkdir "$1"
rc=0
nice -n 12 "$PYTHON_BIN" -Bu fold.py "$@" > "$1/events.jsonl" 2> "$1/log" || rc=$?
printf '%s\n' "$rc" > "$1/status"
exit "$rc"
