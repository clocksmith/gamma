"""One model, four intermediate reading depths. Full exit must replay the known feature hashes."""
import json
from pathlib import Path
import resource
import sys
from time import perf_counter
import torch as t
from mask import runtime,attach,Resident,check,raw,sha,emit

LAYOUT='4e66fdadcd9ea18bf5adb9fa5cee296866a365517b592c4887ace92ab97ffe8a'
FINAL='707d1840221cf4a864c416701a7ca7eab65b427fa89d538d7d66b98c53b70aff'
ORDER=(*range(6),*range(6,18),*range(6,18),*range(6,18),*range(18,24))
DEPTH=(6,18,30,42)


def tree(row):
    from run import Paths
    p=Paths(row['ids'])
    ends=[]
    for ids,j,marks in zip(row['ids'],p.ends,row['positions'],strict=True):
        path=[q for q in range(j+1) if p.dist[j,q]>=0]
        check([p.ids[q] for q in path]==ids and len(path)==len(ids),'order')
        check(marks==sorted(set(marks)) and 0<=min(marks)<=max(marks)<len(ids)-1,'word')
        ends.extend([j]+[path[q] for q in marks])
    check(len(p.ids)==row['nodes'],'tree')
    p.ends=ends
    return p


def observe(m,p):
    from backprop import features
    saved={k:vars(m)[k] for k in ('dist','conv') if k in vars(m)}
    check('block' not in vars(m),'hook')
    old=m.block
    states={}
    index=0
    def block(i,h,memory,msg):
        nonlocal index
        check(i==ORDER[index],'order')
        x=old(i,h,memory,msg)
        index+=1
        if index in DEPTH:
            states[index]=x[p.ends].detach().contiguous()
        return x
    try:
        m.block=block
        states[48]=features(m,p).detach().contiguous()
        check(index==48 and list(states)==[*DEPTH,48],'all')
    finally:
        del m.block
        for k in ('dist','conv'):
            if k in saved:setattr(m,k,saved[k])
            elif k in vars(m):delattr(m,k)
    return states


def main(src,out):
    import hashlib
    begin=perf_counter()
    runtime('st15_read_calls','open prompts and word indices')
    check(sha(src.read_bytes())==LAYOUT,'plan')
    batches=json.loads(src.read_bytes())
    check(len(batches)==24 and all(set(r)=={'ids','positions','nodes','checksum'} and
        len(r['ids'])==len(r['positions'])==16 for r in batches),'plan size')
    run=Resident(attach())
    digest={k:hashlib.sha256() for k in (*DEPTH,48)}
    size=0
    def clock():
        wall=perf_counter()-begin
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        check(wall<1200 and peak<52*2**20,'limits')
        return dict(seconds=wall,peak=peak)
    emit(event='study',layout=LAYOUT,depths=DEPTH)
    for i,row in enumerate(batches):
        p=tree(row)
        x=observe(run.model,p)
        u=len(p.ends)
        check(all(v.shape==(u,2304) and v.dtype==t.float32 and t.isfinite(v).all() for v in x.values()),'shape')
        check(sha(raw(x[48]))==row['checksum'],'replay')
        for k,v in x.items():
            digest[k].update(raw(v))
            if k!=48:
                with (out/(str(k)+'.states')).open('xb' if i==0 else 'ab') as f:f.write(raw(v))
        size+=u
        emit(event='batch',index=i,nodes=len(p.ids),positions=u,digests={k:sha(raw(v)) for k,v in x.items()},**clock())
    files={k:v.hexdigest() for k,v in digest.items()}
    check(size==3284 and files[48]==FINAL,'full')
    for k in DEPTH:check(sha((out/(str(k)+'.states')).read_bytes())==files[k],'file')
    run.verify('reader',full=True)
    emit(event='complete',positions=size,digests=files,**clock())


if __name__=='__main__':
    main(*(Path(f).resolve() for f in sys.argv[1:]))
