#!/usr/bin/env bash
source "$(dirname "$0")/env.sh"
test -d "$MODEL"
WITH_TENSORS=1 bash verify.sh
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export GRID_LIB=$work/bridge.so
sh compile.sh live
source_words(){
    nice -n 15 python3 -B ../response/handoff.py --send "$MODEL"
}
source_words|nice -n 15 python3 -B pooled.py --stream >"$work/ref.json"
source_words|nice -n 15 python3 -B trajectory.py --stream >"$work/live.json"
python3 -B - "$work" <<'PY'
from audit import check,load,audit
import sys
p=sys.argv[1]
q=load(p+'/ref.json')
r=load('grouped.json')
for k in ('alphabet','rows','cols','block'):check(q[k]==r[k],k)
for site,x in q['sites'].items():
    y=r['sites'][site]
    for k in x:
        if k!='norms':check(x[k]==y[k],k)
    for mask,row in x['norms'].items():
        for k,v in row.items():check(abs(v-y['norms'][mask][k])<=max(1e-30,abs(v)*1e-10),'energy')
fresh=load(p+'/live.json')
old=load('checked-mac.json')
check(audit(p+'/live.json')==load('audited.json'),'offline audit')
for name,d in fresh['modes'].items():check(d['roots']==old['modes'][name]['roots'],'all roots')
print('Full fresh replay passed.')
PY
