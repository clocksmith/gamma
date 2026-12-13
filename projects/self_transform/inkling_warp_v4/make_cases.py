import json
from pathlib import Path

instruction='Use only the top-level fields offset and storedBytes. Both must be integers. Ignore alternate names and nested objects. '
label=instruction+'Can the exact byte range be determined? Reply only YES or NO.'
joint=instruction+'If either is missing or invalid, reply only NO. Otherwise return only the JSON string "bytes=START-END" with inclusive end.'
serializer=json.load(open('supports.json'))['strict-range-string'][0]['messages'][0]['content']
def messages(system,x):
    return [dict(role='system',content=system),dict(role='user',content=json.dumps(x,separators=(',',':')))]
def case(i,x):
    ok=all(type(x.get(k)) is int for k in ('offset','storedBytes'))
    ans='NO' if not ok else 'YES'
    return dict(id=i,record=x,label=ans,expected=json.dumps('bytes=%s-%s'%(x['offset'],x['offset']+x['storedBytes']-1)) if ok else ans,
                decision=messages(label,x),joint=messages(joint,x),serialize=messages(serializer,x))
fit=[dict(offset=64,storedBytes=16),dict(offset=96,estimatedBytes=32),dict(offset=400,storedBytes=50,extra=1),dict(start=300,storedBytes=70)]
dev=[dict(offset=100,storedBytes=10,estimate=20),dict(offset=100,meta=dict(storedBytes=10)),dict(offset=None,storedBytes=15,origin=800),
     dict(storedBytes=15,offset=800,meta=dict(offset=0)),dict(meta=dict(offset=20),storedBytes=30),dict(offset=0,storedBytes=30),
     dict(start=9,storedBytes=20,offset=500),dict(offset=500,storedBytes=None,bytes=20)]
Path('decision.json').write_text(json.dumps({k:[case(i,x) for i,x in enumerate(v)] for k,v in [('fit',fit),('dev',dev)]},indent=1)+'\n')
