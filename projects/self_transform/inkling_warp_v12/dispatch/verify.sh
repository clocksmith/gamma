#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
python3 -B verify_desks.py "${@}"|cmp - reported.json
echo "Verified new desk pairs, dispatch scores, byte cost and outside veto."
