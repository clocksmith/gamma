#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c ENUM.sha256
nice -n 10 python3 -B alphabets.py|cmp - small.json
nice -n 10 python3 -B check_classes.py orbits.tsv|cmp - audit.json
python3 -B rate_tables.py|cmp - TABLES.md
if [[ "${REBUILD:-0}" == 1 ]];then
    tmp=$(mktemp -d)
    trap 'rm -f "$tmp/generate"; rmdir "$tmp"' EXIT
    nice -n 10 c++ -std=c++17 -O3 -Wall -Wextra -Werror classes.cpp -o "$tmp/generate"
    nice -n 10 "$tmp/generate"|cmp - orbits.tsv
fi
