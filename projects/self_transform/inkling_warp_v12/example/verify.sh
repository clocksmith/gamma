#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
python3 -B build.py |cmp - pair.html
if test "${WITH_BROWSER:-0}" = 1; then
    nice -n 15 python3 -B test_demo.py |cmp - checks.json
fi
echo 'One pair verified.'
