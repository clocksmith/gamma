#!/usr/bin/env bash
source "$(dirname "$0")/env.sh"
umask 077
test -d "$MODEL"
test ! -e native
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
grep -q 'avx512f' /proc/cpuinfo
WITH_TENSORS=1 bash verify.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export MAP_LIB=$work/maps.so
sh compile.sh live
mkdir native
source_words(){
    nice -n 15 python3 -B ../response/handoff.py --send "$MODEL"
}
source_words | nice -n 15 timeout 300s python3 -B writer.py --check >native/checked.json
python3 -B - <<'PY'
from verdict import *
baseline=read('numerical.json')['check']
test=audit(read('destinations.json'),read('native/checked.json'))
check(test['lanes']==16 and test['team']==6,'native')
check([r['moves_sha256'] for r in test['runs']]==[r['moves_sha256'] for r in baseline['runs']],'native comparison')
print('Both modes independently verified.')
PY
source_words | nice -n 15 timeout 300s python3 -B writer.py --clock >native/speed.json
python3 -B verdict.py native >measured.json
python3 -B - <<'PY'
from verdict import read
r=read('measured.json')['clock']
for x in r['runs']:print(x['mode'],x['changes'],x['oldest'],x['entry_ms'],x['exit_ms'])
print(r['speed'])
PY
