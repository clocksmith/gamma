#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
python3 -B build.py | cmp - replay.html
if test "${WITH_BROWSER:-0}" = 1; then node test_page.cjs; fi
echo 'Replay page verified.'
