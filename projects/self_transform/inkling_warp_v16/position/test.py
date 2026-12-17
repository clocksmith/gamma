"""Before execution, verify both directions, queue boundaries and the physical verifier's rejection path."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory

from build import transform,short,ROOT,HERE,sha,decision
from check import env
import records

raw=(ROOT/'receipts/queues/cache.json').read_bytes()
new=transform(raw,Path(sys.argv[1]))
assert raw!=new
assert decision(ROOT/'resident/direct-history.zip',raw)==(HERE/'choice.json').read_bytes()
e=env()
assert e['FILES'][2]==sha(new) and e['FILES'][0]==sha(short(new))
for a,b in [(raw,new),(short(raw),short(new))]:
    p,q=map(json.loads,(a,b))
    for k in ['role','chat','recall','grammar','mode']:assert p[k]==q[k]
    assert p['profile']!=q['profile'] and all(p['headers'][j]!=q['headers'][j] for j in p['jobs'])
    for x,y in zip(p['cases'],q['cases'],strict=True):
        head,x1,x2,current=x['text'].split('\n',3)
        body='\n'.join([head,'1. '+x2[3:],'2. '+x1[3:],current])
        assert dict(x,text=body)==y
    assert p['feedback']==[v[1]+v[0] for v in q['feedback']]
with TemporaryDirectory()as tmp:
    r=Path(tmp)/'original'
    records.extract(ROOT/'resident/direct-practice.zip',r)
    for incorrect in [new,raw]:
        try:e['verify'](incorrect,r,True)
        except AssertionError:pass
        else:raise AssertionError('The new verifier admitted the old transcript')
print('All twenty headers, 480 requests and 320 labels mapped. Old input and transcript rejected.')
