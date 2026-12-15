#!/usr/bin/env bash
source "$(dirname "$0")/env.sh"
test -d "$MODEL"
WITH_TENSORS=1 bash verify.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export MAP_LIB=$work/map.so
sh compile.sh live
source_words(){
    nice -n 15 python3 -B ../response/handoff.py --send "$MODEL"
}
source_words|nice -n 15 python3 -B direct.py --stream >"$work/direct.json"
source_words|nice -n 15 python3 -B writer.py --check >"$work/live.json"
python3 -B - "$work" <<'PY'
from verdict import *
def compare(a,b):
    if type(a)==dict:
        check(a.keys()==b.keys(),'keys')
        for k in a:compare(a[k],b[k])
    elif type(a)==float:
        check(math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-32),'squared norms')
    else:check(a==b,'integer or digest')
q=Path(sys.argv[1])
ref=read(q/'direct.json')
compare(ref,read('destinations.json'))
tested=audit(ref,read(q/'live.json'))
old=read('numerical.json')['check']
check([x['moves_sha256'] for x in tested['runs']]==[x['moves_sha256'] for x in old['runs']],'trajectory')
print('The full BF16 input stream produced the same seven edited states and exact reversals.')
PY
