#!/bin/bash
source "$(dirname "$0")/env.sh"
test -d "$MODEL"
WITH_TENSORS=1 bash verify.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export MASK_LIB=$work/pairs.so MAP_LIB=$work/pairs.so HYBRID_DOT=$work/read.so
sh compile.sh live
send(){
    nice -n 15 python3 -B ../response/handoff.py --send "$MODEL"
}
send|nice -n 15 python3 -B reference.py --stream >"$work/expected.json"
send|nice -n 15 python3 -B crosscheck.py --stream >"$work/raw.json"
python3 -B - "$work" <<'PY'
from ledger import *
def same(a,b):
    if isinstance(a,dict):
        need(a.keys()==b.keys(),'keys')
        for k in a:same(a[k],b[k])
    elif isinstance(a,float):need(math.isclose(a,b,rel_tol=1.e-10,abs_tol=1.e-32),'norms')
    else:need(a==b,'reference')
p=Path(sys.argv[1])
ref=read(p/'expected.json')
same(ref,read('expected.json'))
print('Exact recovery and',checks(ref,read(p/'raw.json'),read('arm.json'))['equal_products'],'matching products')
PY
