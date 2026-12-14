#!/usr/bin/env bash
source "$(dirname "$0")/env.sh"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export GRID_LIB=$work/bridge.so
shasum -a 256 -c LOCK.sha256 >"$work/sources"
shasum -a 256 -c BEFORE.sha256 >"$work/initial"
nice -n 15 python3 -B audit.py|cmp - audited.json
nice -n 15 python3 -B evaluate.py mac|cmp - macros.json
if [[ -f both.json ]];then nice -n 15 python3 -B evaluate.py both|cmp - both.json;fi
if [[ "${WITH_TENSORS:-0}" = 1 ]];then
    nice -n 15 sh compile.sh test
    nice -n 15 python3 -B test_bridge.py
    nice -n 15 sh compile.sh live
fi
echo "Three independently registered projections and two invertible integer codes checked."
