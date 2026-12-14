#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
python3 -B replay.py --check
export PYTHONPATH=../turns
python3 -B test_semantics.py
python3 -B test_translate.py
tmp=$(mktemp -d)
trap 'rm -f "$tmp"/{retain.json,inventory.json,cases_lang.json,routed.so};rmdir "$tmp"' EXIT
ln -s "$PWD"/../../inkling_warp_v11/signed/retain.json "$tmp"/retain.json
for s in inventory.json cases_lang.json;do ln -s "$PWD"/"$s" "$tmp"/"$s";done
python3 -B judge_languages.py languages-run "$tmp"|cmp - language-qualification.json
python3 -B language_tables.py language-qualification.json|cmp - TABLES.md
if test "${WITH_TENSORS:-0}" = 1;then
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 ROUTED="$tmp/routed.so"
    cc -std=c11 -O3 -fPIC -shared -Wall -Wextra -Werror routed.c -o "$ROUTED"
    nice -n 15 python3 -B check_routed.py
fi
echo "Checked numerical coverage, retained answers, complete generation and qualification."
