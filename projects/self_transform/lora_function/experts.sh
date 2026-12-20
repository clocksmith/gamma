#!/usr/bin/env bash
# Same environment as locate.sh.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}"
: "${LANG_FILES:?}"
sha256sum -c --quiet LOCATE.sha256 EXPERTS.sha256
mkdir ../experts02
rc=0
nice -n 12 "$PYTHON_BIN" -Bu experts.py > ../experts02/events.jsonl 2> ../experts02/log || rc=$?
printf '%s\n' "$rc" > ../experts02/status
exit "$rc"
