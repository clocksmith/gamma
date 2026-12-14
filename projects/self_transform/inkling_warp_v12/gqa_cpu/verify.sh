#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh|cmp - LOCK.sha256
export PYTHONPATH=../siblings:../lifts:../response:../packed_cpu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sed 's/"bits": 512/"bits": 0/' amd-check.json|cmp - arm-check.json
python3 -B verify_gqa.py amd-gqa.json ../generation/functions-run ../response/domain.json|cmp - verdict-gqa.json
python3 -B time_table.py |cmp - TABLES.md
if [[ "${WITH_TENSORS:-0}" = 1 ]];then
    wd=$(mktemp -d)
    trap 'rm -rf "$wd"' EXIT
    export LIFT="$wd/verify.so"
    libs=(-O3)
    if test "$(uname)" != Darwin;then libs+=(-lcrypto);fi
    cc -std=c11 -I../lifts -I../packed_cpu -I../siblings -Wall -Werror -Wextra -fPIC -shared packed_gqa.c ../siblings/gqa_pair.c "${libs[@]}" -o "$LIFT"
    nice -n 15 python3 -B test_engine.py|sed 's/"bits": 512/"bits": 0/'|cmp - arm-check.json
fi
echo 'Both sets of 100 destination checks, timing decisions and scalar comparison verified.'
