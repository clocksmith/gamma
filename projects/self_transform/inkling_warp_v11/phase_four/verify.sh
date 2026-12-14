#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c ENUM.sha256
python3 -B tables.py --turns |cmp - turns.json
python3 -B tables.py |cmp - TABLES.md
nice -n 10 python3 -B recount.py |cmp - profile.txt
if [[ "${WITH_TENSORS:-0}" == 1 ]];then
    work=$(mktemp -d)
    trap 'if test -f "$work/solve";then unlink "$work/solve";fi;rmdir "$work"' EXIT
    c++ -std=c++17 -O3 -Wall -Wextra -Werror products.cpp -o "$work/solve"
    nice -n 10 python3 -B classes.py |cmp - classes.json
    nice -n 10 "$work/solve" |cmp - groups.txt
    nice -n 10 python3 -B cross_group.py |cmp - counts.json
fi
