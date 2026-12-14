"""Check reproducible fields of an independent local run."""
import json,sys
from check import read,require,check
a=read('fourth.json')
b=json.load(sys.stdin)
require(check(a)==check(b))
# Acquisition time, RSS and software identifiers may vary.
for key in ['projections','words','strips','total','gross','available','pass_size','remaining']:
    require(a[key]==b[key])
for key in ['index','input_sha','source_bytes','body_sha','framed']:
    require(a['adapter'][key]==b['adapter'][key])
for k in ['high','low']:
    u=a['adapter']['records']
    v=b['adapter']['records']
    require(u['fields'][k]==v['fields'][k])
    for p,q in zip(u[k],v[k],strict=True):
        for f in ['kind','scope','bytes']:require(p[f]==q[f])
print('All numerical frame and projection identities reproduced.')
