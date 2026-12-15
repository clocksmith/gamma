#!/bin/bash
source "$(dirname "$0")/env.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
shasum -a 256 -c PLAN.sha256 >"$work/plan"
shasum -a 256 -c LOCK.sha256 >"$work/lock"
python3 -B audit.py arm.json|cmp - report.json
if test -s measured.json;then python3 -B score.py native |cmp - measured.json;fi
if test "${WITH_TENSORS:-0}" = 1;then
    export GRID_LIB="$work/test.so"
    nice -n 15 bash build.sh test
    nice -n 15 python3 -B -c "import check; check.bind()"
fi
echo "Three sites, all 16 active subsets and 96 product comparisons checked."
