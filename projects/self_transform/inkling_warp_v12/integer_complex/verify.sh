#!/usr/bin/env bash
source "$(dirname "$0")/env.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export MAP_LIB=$work/map.so
shasum -a 256 -c PLAN.sha256 >"$work/plan"
shasum -a 256 -c CODE.sha256 >"$work/lock"
nice -n 15 python3 -B verdict.py |cmp - numerical.json
if [[ -d native ]];then
    nice -n 15 python3 -B verdict.py native|cmp - measured.json
fi
if [[ "${WITH_TENSORS:-0}" = 1 ]];then
    for k in scalar test;do
        sh compile.sh "$k"
        nice -n 15 python3 -B test_maps.py|tee "$work/$k"
    done
    test "$(cut -d" " -f 5 "$work/scalar")" = "$(cut -d" " -f 5 "$work/test")"
    sh compile.sh live
fi
echo 'Three fixed packets, seven independent edited states, original BF16 ends.'
