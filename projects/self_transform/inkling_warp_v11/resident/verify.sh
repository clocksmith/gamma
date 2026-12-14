#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=../field_check:../signed:../duel:.. PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B schedule.py |cmp - schedule.json
python3 -B score_stream.py receipts ../duel ../signed/retain.json |cmp - receipts/verdict.json
python3 -B table_resident.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then
    work=$(mktemp -d)
    export LIB=$work/tile.so
    trap 'rm -f "$LIB";rmdir "$work"' EXIT
    cc -O3 -std=c11 -Wno-unknown-pragmas -Werror -Wall -fPIC -shared tile.c -o "$LIB"
    python3 -B test_resident.py
fi
