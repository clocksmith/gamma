#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=$PWD/../slot_calls:$PWD/../phase_service
shasum -a 256 -c RECEIPT.sha256 >/dev/null
# The original validator pins its source, not a successful verdict.
bash verify.sh
python3 -B test_recount.py
python3 -B recount.py | cmp - recount.json
python3 -B tables.py | cmp - TABLES.md
python3 -B test_scope.py
python3 -B scope.py | cmp - scope.json
python3 -B scope.py --table | cmp - SCOPE.md
echo "Reproduced the rejected reference and corrected timing recount for all 32 turns."
