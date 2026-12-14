#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B check_prices.py |cmp - verdict.json
python3 -B check_prices.py physical |cmp - physical.json
python3 -B tables_groups.py |cmp - TABLES.md
if test "${REGENERATE:-0}" = 1;then
    root=$PWD
    repl=$(mktemp -d ../group-replay.XXXXXXXX)
    cp PLAN.md *.py lock.sh LOCK.sha256 run.sh "$repl/"
    cd "$repl"
    bash run.sh
    for f in products.txt extensions.json enumeration.json all2.bin all3.bin all4.bin verdict.json;do
        cmp "$f" "$root/$f"
    done
    echo "Checked scratch directory $PWD"
fi
