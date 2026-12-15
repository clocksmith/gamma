#!/bin/bash
source "$(dirname "$0")/env.sh"
umask 077
test -d "$MODEL"
test ! -e native
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
grep -q 'avx512f' /proc/cpuinfo
WITH_TENSORS=1 bash verify.sh
mkdir native
export MASK_LIB=$PWD/native/maps.so MAP_LIB=$PWD/native/maps.so HYBRID_DOT=$PWD/native/reads.so
sh compile.sh live
source_words(){
    nice -n 15 python3 -B ../response/handoff.py --send "$MODEL"
}
source_words|nice -n 15 timeout 360s python3 -B crosscheck.py --stream >native/verified.json
python3 -B - <<'PY'
from ledger import *
rec=checks(read('expected.json'),read('native/verified.json'),read('arm.json'))
need(rec['lanes']==16 and rec['threads']==6 and rec['equal_products']==96,'x86 checks')
print('native AVX-512 products within bound, 96 matched')
PY
for name in first second;do
    source_words|nice -n 15 timeout 360s python3 -B bench.py "$name" native/verified.json >"native/$name.json"
done
sha256sum native/maps.so native/reads.so native/maps.so.profile >native/run.sha256
python3 -B ledger.py native >measured.json
python3 -B - <<'PY'
from ledger import read
data=read('measured.json')
print(data['strict'])
for r in data['orders']:
    for label,m in r['methods'].items():print(label,m['changes'],m['oldest'])
    print(r['paired_ratio'])
PY
