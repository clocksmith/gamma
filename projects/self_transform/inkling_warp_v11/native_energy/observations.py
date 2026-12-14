"""Check every preimage, exact perturbation and previous active hash without retained inputs."""
import numpy as np
import math,time
from contextlib import contextmanager
import native as n
from audit import intervals,squares
from choices import need,Capacity
from energy import partition,profiles,Counting,turn

ARMS=('external','straight','pairs','phase','single','exchange','disjoint','bit')
FIXED=ARMS[:4]+ARMS[5:7]

@contextmanager
def installed():
    # This study uses one exclusive writer and the archived two-pass verifier.
    prev=(n.METHODS,n.turn)
    n.METHODS=ARMS
    n.turn=turn
    try:yield
    finally:n.METHODS,n.turn=prev

def grouped(row,free):
    return profiles(partition(row,free)[1])

def certificate(y,free,m):
    possible=grouped(y,None)
    permitted=grouped(y,free)
    K=math.prod(m[m>1].tolist())
    def rep(p):
        return [[e,a,b,z] for e in sorted(p) for (a,b),z in sorted(p[e].items())]
    def limit(p,k):
        try:return 2*Counting(p,k).minimum(K)
        except Capacity:return None
    return dict(K=K,origins=sorted(m[m>1].tolist()),permitted=rep(permitted),all=rep(possible),
                exchange=limit(permitted,'exchange'),disjoint=limit(permitted,'disjoint'),
                lower=limit(possible,'exchange'),fixed_lower=limit(possible,'disjoint'))

def observation(w,ab):
    import hashlib
    begin=time.perf_counter()
    hashes={k:hashlib.sha256() for k in ARMS}
    v={k:dict(cells=0,rows=0,cost=0,peak=0,different=0,error=0.) for k in ARMS}
    proof=[]
    norm=0.
    external=n.Stream()
    for sl in n.tiles(len(w)):
        q=w[sl]
        d=n.change(ab,sl)
        target=q.view('f2').astype('f8')+d
        norm+=squares(d)
        y,first,m,digit,free=n.inspect(q,d,0)
        intervals(q,d,y,first,m,digit,free)
        hist=np.sort(y,axis=1)
        some=np.flatnonzero((m>1).any(1)).tolist()
        cert=[dict(row=sl.start+i,**certificate(y[i],free[i],m[i])) for i in some]
        proof.extend(cert)
        for k in ARMS:
            a=v[k]
            if 'rejected' in a:continue
            try:z=n.tile(q,d,k,False,external if k=='external' else None)
            except Capacity as ex:
                v[k]=dict(rejected=sl.start,cause=str(ex))
                continue
            need(np.array_equal(z>>1,y>>1),'high bits')
            hashes[k].update(z)
            x=z.view('f2').astype('f8')
            a['cells']+=int(np.count_nonzero(z!=y))
            a['rows']+=int((z!=y).any(1).sum())
            a['different']+=int((np.sort(z,axis=1)!=hist).any(1).sum())
            if k in FIXED:need(a['different']==0,'histogram')
            a['error']+=squares(x-target)
            # One exact integer in units of 2^-48 per row. Sum in Python.
            distance=(x-y.view('f2'))*2.**24
            if len(q):
                costs=np.square(distance).sum(1).tolist()
                need(all(c.is_integer() and c<2**53 for c in costs),'large row cost')
                a['cost']+=sum(map(int,costs))
                a['peak']=max(a['peak'],int(max(costs)))
                if k in ('exchange','disjoint'):
                    for ci,i in zip(cert,some,strict=True):
                        need(ci[k] is not None and costs[i]<=ci[k],'bound')
        del q
    for k,a in v.items():
        if 'rejected' not in a:a['sha']=hashes[k].hexdigest()
    need(external.idx==sum((c['K']-1).bit_length() for c in proof),'packed stream')
    return dict(reference_energy=norm,arms=v,packed=len(external.finish()),certificates=proof,
                audit_s=time.perf_counter()-begin)
