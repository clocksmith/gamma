"""Generated data only. Exercise the actual suffix, paired representation and Q16 writes."""
from pathlib import Path
import json,tempfile
import numpy as np
import torch as t
import smoke_query as s
import qr
import guard_probes as g
from turn_guard import need,METHODS

@t.no_grad()
def run(where):
    t.manual_seed(713)
    t.set_num_threads(1)
    group=g.GROUPS[0]
    g.OUT=where/'now'
    (g.OUT/group).mkdir(parents=True)
    src=where/'runs'/group
    src.mkdir(parents=True)
    api,Paths=s.source()
    m=s.model(api)
    live=qr.Query(m)
    binary=qr.packet(live.base,np.random.default_rng(73).integers(0,3,qr.PAIRS))
    adapter=g.orig.encode('lora',(t.randn(4,qr.WIDTH)*.006,t.randn(qr.OUTPUT,4)*.006),live)
    (src/'lora.bin').write_bytes(adapter)
    (src/'integer.bin').write_bytes(binary)
    g.store(src/'locked.json',dict(integer=qr.sha(binary),lora=qr.sha(adapter)))
    events=[]
    def emit(event,**parts):
        events.append(json.loads(json.dumps(dict(event=event,**parts),allow_nan=False)))
    panels={}
    for i,split in enumerate(('fit','keep','val','more')):
        groups=[s.batch(api,Paths,i*4+j) for j in range(4 if i==0 else 1)]
        panels[split]=g.capture(api,m,groups,group,split,emit)
    frozen=g.prepare(live,group,panels['fit'],panels['keep'],where,emit)
    g.evaluate(api,live,panels,group,where,frozen,emit)
    need([e['arm'] for e in events if e['event']=='eval']==list(METHODS),'order')
    for e in events:
        if e['event']=='eval':
            for r in e['profiles'].values():
                if 'check' in r:need(r['check']['error']<=.001 and r['check']['changes']==0,'reference')
    print('Generated block passed all suffix comparisons and independent inverse tests.')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:run(Path(tmp))
