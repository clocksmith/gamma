"""Build only fitting inputs and the existing classifier for the checkpoint-side compiler."""
from pathlib import Path
import json
from hashlib import sha256
import sys
from desks import inputs
from field_data import states

TEACHER='4eb7b46bed666a301e67457e2c49a2ceaddd9415601873058ce8d810ed0c0d1d'


def pack(source,hidden,weights,output):
    out=Path(output)
    out.mkdir(exist_ok=True)
    tasks=list(inputs(source))
    h=states(source,hidden)
    local={}
    raw=bytearray()
    for d,f,v,_ in tasks:
        local[d]=sorted({k for r in f+v for k,z in r['args']})
        for r in f+v:
            raw+=h[r['case']].astype('<f4').tobytes()
    assert len(raw)==2172*2304*4
    fit=json.loads((hidden/'features.json').read_bytes())['batches']['fit']
    assert {k for b in fit['batches'] for k in b['keys']}=={r['case'] for _,f,v,_ in tasks for r in f+v}
    counts=[len(r['tags']) for d,f,v,q in tasks for r in f+v]
    assert len(counts)==256 and sum(counts)==1916
    weights=(weights/TEACHER).read_bytes()
    assert sha256(weights).hexdigest()==TEACHER
    info=json.dumps([local,counts],separators=(',',':')).encode()
    for k,x in (('task',info),('fit',raw),('detectors',weights)):
        with (out/k).open('xb') as f:f.write(x)
        print(k,len(x),sha256(x).hexdigest())


if __name__=='__main__':
    pack(*map(Path,sys.argv[1:]))
