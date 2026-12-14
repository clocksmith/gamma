#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B assess.py |cmp - verdict.json
python3 -B tables_fleet.py |cmp - TABLES.md
python3 -B compare_archive.py archive archive
if test "${WITH_TENSORS:-0}" = 1;then
    source setup.sh
    nice -n 10 python3 -B test_fleet.py
    python3 -B -c 'from pathlib import Path;import labels;assert labels.generate()==Path("decoder.bin").read_bytes()'
fi
