#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
if test "$#" = 1; then
    python3 -B verify_desks.py "$1"|cmp - reported.json
else
    test "$#" = 0
    python3 -B verify_desks.py|cmp - reported.json
fi
echo "Verified new desk pairs, dispatch scores, byte cost and outside veto."
