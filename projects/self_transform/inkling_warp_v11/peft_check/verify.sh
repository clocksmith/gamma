#!/bin/bash
set -euo pipefail
shasum -a 256 -c RECEIPT.sha256
python3 -B report.py | cmp - README.md
python3 -B -c 'import inspect_hub,compare,report'
