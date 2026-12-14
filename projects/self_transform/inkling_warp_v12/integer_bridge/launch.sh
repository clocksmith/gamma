#!/usr/bin/env bash
source "$(dirname "$0")/env.sh"
umask 077
test ! -d first
test -d "$MODEL"
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
grep -q 'avx512f' /proc/cpuinfo
WITH_TENSORS=1 bash verify.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export GRID_LIB=$work/bridge.so
sh compile.sh live
mkdir first second
measure(){
    echo "$1 $2 $(date -u +%FT%TZ)"
    nice -n 15 python3 -B ../response/handoff.py --send "$MODEL" |
        nice -n 15 timeout 240s python3 -B clock.py "$2" "$1" >"$1/$2.json"
}
for m in grid embedded stream embedded-bf stream-bf;do measure first "$m";done
for m in stream-bf embedded-bf stream embedded grid;do measure second "$m";done
python3 -B evaluate.py both >both.json
python3 -B - <<'PY'
from audit import load
d=load('both.json')
for k,v in d['orders'].items():
    for a,t in v.items():print(k,a,t['changes'],t['entry_ms'],t['exit_ms'])
print('strict speed',d['strict_speed'],'paired',d['faster'])
PY
