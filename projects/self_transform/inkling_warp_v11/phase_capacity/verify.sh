#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c LOCK.sha256
(cd ../native_library;bash verify.sh)
python3 -B test_bounds.py
python3 -B blocks.py|cmp - capacities.json
python3 -B audit.py ../native_library/measured|cmp - result.json
python3 -B tables.py|cmp - TABLES.md
