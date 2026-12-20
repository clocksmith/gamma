#!/usr/bin/env bash
# install.sh FITTED OUTPUT: one-bit translation, the recorded one-bit winner and eight-bit translation, with no LoRA loaded.
set -euo pipefail
source ../inkling_warp_v14/cpu.sh
: "${IW12_SERVICE:?}"
: "${LANG_FILES:?}"
sha256sum -c --quiet FIT.sha256 INSTALL.sha256
winner=$("$PYTHON_BIN" -c 'import json, sys
rows = [json.loads(x) for x in open(sys.argv[1])]
print(next(e["name"] for e in rows if e["event"] == "winner" and e["bits"] == 1))' "$1/events.jsonl")
mkdir "$2"
rc=0
nice -n 12 "$PYTHON_BIN" -Bu install.py "$1" "$2" --arms constant-1 "$winner-1" constant-8 > "$2/events.jsonl" 2> "$2/log" || rc=$?
printf '%s\n' "$rc" > "$2/status"
exit "$rc"
