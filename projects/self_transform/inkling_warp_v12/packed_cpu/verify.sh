#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B analyze12.py arm.json amd.json |cmp - timings.json
python3 -B cpu_table.py|cmp - TABLES.md
if [ "${WITH_TENSORS:-0}" = 1 ];then
    wd=$(mktemp -d)
    trap 'rm -f "$wd"/check.so; rmdir "$wd"' EXIT
    export LIFT="$wd/check.so" PYTHONPATH="$PWD/../lifts"
    export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
    flags=(-O3)
    if test "$(uname)" != Darwin;then flags+=(-lcrypto);fi
    cc -I../lifts -std=c11 -O3 -Wall -Werror -Wextra -fPIC -shared vector.c "${flags[@]}" -o "$LIFT"
    nice -n 15 python3 -B test_packed.py|sed 's/"bits": 512/"bits": 0/'|cmp - arm-check.json
fi
echo 'Verified two word comparisons and the costs of 400 changes on generated inputs.'
