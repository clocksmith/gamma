#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c LOCK.sha256 >/dev/null
python3 -B test_explain.py
if [[ -f decomposition.json ]];then
    python3 -B explain.py | cmp - decomposition.json
    python3 -B summary.py | cmp - TABLES.md
fi
