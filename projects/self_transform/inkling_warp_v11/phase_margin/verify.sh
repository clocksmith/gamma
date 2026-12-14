#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c INPUTS.sha256
python3 -B margins.py|cmp - receipt.json
python3 -B reverse.py
python3 -B tables_margin.py|cmp - TABLES.md
