#!/usr/bin/env bash
# fit.sh OUTPUT then fit.py's options, such as --families 2 --layers 6 7 8. Same environment as locate.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
sha256sum -c --quiet FIT.sha256
out=$1
shift
mkdir "$out"
rc=0
nice -n 12 "$PYTHON_BIN" -Bu fit.py ../locate01 ../direct01/rank1.bin ../bundle.so "$out" "$@" > "$out/events.jsonl" 2> "$out/log" || rc=$?
printf '%s\n' "$rc" > "$out/status"
exit "$rc"
