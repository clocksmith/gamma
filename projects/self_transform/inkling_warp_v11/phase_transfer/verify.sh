#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
(cd ../phase_head;python3 -B compare_logger.py |cmp - agreement.json)
python3 -B eligible.py ../phase_head/verdict.json |cmp - eligibility.json
python3 -B -m unittest test_stats
if test -n "${PUBLIC_SOURCE:-}";then
    python3 -B score_keys.py "$PUBLIC_SOURCE"|cmp - labels.json
fi
python3 -B score_keys.py
python3 -B tables_transfer.py|cmp - TABLES.md
python3 -B desks.py|cmp - destinations.json
if test "${WITH_TENSORS:-0}" = 1;then
    export PYTHONPATH=.:../phase_head:../phase_shell:../bithead:../fold
    work_native=$(mktemp -d)
    export ORBIT_LIB="$work_native/combo.so"
    trap 'if test -f "$ORBIT_LIB"; then unlink "$ORBIT_LIB";fi; rmdir "$work_native"' EXIT
    cc -std=c11 -Wall -Werror -O3 -shared -fPIC ../phase_head/native.c ../phase_shell/carrier.c -o "$ORBIT_LIB"
    nice -n 10 python3 -B -m unittest test_transfer
fi
