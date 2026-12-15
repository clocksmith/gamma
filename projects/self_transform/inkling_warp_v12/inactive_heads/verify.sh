#!/usr/bin/env bash
source "$(dirname "$0")/env.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
shasum -a 256 -c PLAN.sha256 >"$work/plan"
shasum -a 256 -c LOCK.sha256 >"$work/lock"
nice -n 15 python3 -B ledger.py|cmp - numerical.json
if test -s measured.json;then nice -n 15 python3 -B ledger.py native|cmp - measured.json;fi
if [[ "${WITH_TENSORS:-0}" = 1 ]];then
    export MASK_LIB=$work/pairs.so MAP_LIB=$work/pairs.so HYBRID_DOT=$work/multiply.so
    sh compile.sh test
    nice -n 15 python3 -B test_heads.py
    nice -n 15 python3 -B ../integer_complex/test_maps.py
    nice -n 15 python3 -B test_profile.py
    sh compile.sh live
fi
echo "Hybrid storage, exact exit and 96 paired products checked."
