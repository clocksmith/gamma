"""Follow-up on the six even displacement columns. Offline only."""
import numpy as np
from fractions import Fraction
import hashlib,os,json,sys
from pathlib import Path
from handoff import need
import real_sites,rank_gqa
import matrix_rank
import group_ops as op


def rank6(patterns):
    pivots={}
    for pat in patterns:
        v=list(map(Fraction,pat))
        for i in range(len(v)):
            if not v[i]:continue
            if i in pivots:
                v=[x-v[i]*y for x,y in zip(v,pivots[i])]
            else:
                pivots[i]=[x/v[i] for x in v]
                break
    return len(pivots)


def inspect(x,y,axis,s):
    d=matrix_rank.image(x,y)
    untouched=rank_gqa.SELECT
    total=d[:,untouched].copy()
    cols=[384*(4^axis)+128+d for d in range(48,54)]
    chosen=np.isin(untouched,cols)
    watched=total[:,chosen]
    other=total[:,~chosen]
    need(watched.shape==(2304,6) and len(other[0])==2042,'counts')
    raw=s.expand()[:2304].astype(np.int32)
    need((raw!=0).all() and np.all((watched==0)|(watched==raw[:,None]*24)),'form')
    distinct,counts=np.unique(watched!=0,axis=0,return_counts=True)
    patterns=[''.join('1' if b else '0' for b in v) for v in distinct]
    tiny=rank6(patterns)
    need(tiny==int(np.linalg.matrix_rank(distinct.astype(float))),'six column rank')
    initial=np.ascontiguousarray((other&1).astype('u1'))
    sub=rank_gqa.scalar(initial)
    need(sub==rank_gqa.transpose(initial)==2042,'complement')
    total[:,chosen]//=8
    u=(total&1).astype('u1')
    rank=rank_gqa.scalar(u)
    need(rank==rank_gqa.transpose(u),'scaled parity')
    refined=rank
    if rank<sub+tiny:
        # Subtract a column with the fewest zero positions. Divide the difference
        # by its exact gcd. Each step preserves rational column rank.
        v=watched.copy()
        j=int(np.argmax((v!=0).sum(0)))
        for k in range(6):
            if k!=j:v[:,k]-=v[:,j]
        divisor=np.maximum(1,np.gcd.reduce(abs(v),axis=0))
        v//=divisor
        total[:,chosen]=v
        u=(total&1).astype('u1')
        refined=rank_gqa.scalar(u)
        need(refined==rank_gqa.transpose(u),'difference parity')
    return dict(axis=axis,cols=cols,patterns=dict(zip(patterns,counts.tolist())),tiny=tiny,complement=sub,
                scaled=rank,difference=refined,upper=2042+tiny,lower=max(refined,rank),
                sha=hashlib.sha256(watched.astype('<i4').tobytes()).hexdigest())


def main():
    need(sys.argv[1:]==['--after-parity'],'study')
    initial=real_sites.domain()
    info=json.loads(Path('real_sites.json').read_bytes())
    x=initial[11].copy()
    runtime=op.Runtime(initial,os.environ['LIFT'])
    r=[]
    for axis in (0,1):
        packet=real_sites.make(0,axis,3)[0]
        sha=runtime.move([packet])['states']
        need(sha==info['proof'][5*axis+3]['sha'],'identical case')
        r.append(inspect(x,initial[11],axis,op.decode(packet)[0]))
        need(runtime.move([])['states']==runtime.root,'restored')
    print(json.dumps(r,sort_keys=True,indent=1))


if __name__=='__main__':main()
