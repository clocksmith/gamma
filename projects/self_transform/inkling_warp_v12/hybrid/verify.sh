#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash check_shape.sh
export PYTHONPATH=../generation
python3 -B judge_hybrid.py hybrid-run ../generation/functions-run ../generation|cmp - hybrid-outcome.json
python3 -B hybrid_tables.py|cmp - TABLES.md
echo 'Repeated scores, all device roots, functions, factual probes and final bytes checked.'
