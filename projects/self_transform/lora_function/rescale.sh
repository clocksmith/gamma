#!/usr/bin/env bash
# rescale.sh FITTED OUTPUT. Same environment as fit.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
sha256sum -c --quiet FIT.sha256 RESCALE.sha256
mkdir "$2"
rc=0
nice -n 12 "$PYTHON_BIN" -Bu rescale.py ../locate01 ../direct01/rank1.bin ../bundle.so "$1" "$2" > "$2/events.jsonl" 2> "$2/log" || rc=$?
printf '%s\n' "$rc" > "$2/status"
exit "$rc"
