"""Offline audit. Counts and inversion rank statistics never feed an encoder."""
from collections import Counter
import math
import hashlib,time
import numpy as np
from native import ALPH,inspect,change,tiles,METHODS,Stream,tile
from choices import plans,bins,need,Capacity

def intervals(w,d,y,first,m,digit,free):
    # Check both ends of every proposed interval and the next element on either side.
    # A finite monotone sum cannot have another isolated preimage.
    def add(x):return (x.view('f2').astype('f8')+d).astype('f2').view('u2')
    need(np.array_equal(add(w),y),'FP16 target')
    need((first+m<=8704).all() and (m>digit).all() and np.array_equal(ALPH[first+digit],w),'digit')
    last=first+m-1
    for r in (first,last):
        need(np.array_equal(add(ALPH[r]),y),'interval endpoint')
    single=m==1
    for r in (first.astype('i4')-1,last.astype('i4')+1):
        exists=(r>=0)&(r<8704)
        neighbour=add(ALPH[r.clip(0,8703)])
        need(not ((neighbour==y)&exists).any(),'interval not maximal')
        single&=~(((neighbour>>1)==(y>>1))&exists)
    need(np.array_equal(single,free),'free list')

def compress(g):
    return [[a,b,n] for (a,b),n in sorted(Counter((min(a,b),max(a,b)) for _,a,b in g).items())]
def certificate(row,free,m):
    idx=m>1
    factors=m[idx].tolist()
    K=math.prod(factors)
    _,possible=bins(row)
    _,safe=bins(row,free)
    try:T=plans(safe,K)[1]
    except Capacity:T=None
    try:L=plans(possible,K)[1]
    except Capacity:L=None
    return dict(m=sorted(factors),K=K,bits=(K-1).bit_length(),free=int(free.sum()),
                eligible=compress(safe),all_bins=compress(possible),
                restricted=T,unrestricted=L)

def gap(y,z):
    return int(np.abs(y.astype('i4')-z).max())

def squares(x):return float((x*x).sum(dtype=np.float64))

def audit(w,adapter):
    tic=time.perf_counter()
    receivers={k:hashlib.sha256() for k in METHODS}
    records={k:dict(changed=0,rows_changed=0,upper=0,largest=0,disturbance=0.,error=0.,histogram=0) for k in METHODS}
    external=Stream()
    stats=dict(failed_subtraction=0,failed_snap=0,energy=0.,aliases=0,peak_alias=1,peak_shift=0.)
    proof=[]
    for sl in tiles(len(w)):
        q=w[sl]
        d=change(adapter,sl)
        y,first,m,digit,free,sub,snap=inspect(q,d,4)
        intervals(q,d,y,first,m,digit,free)
        need(np.array_equal(sub,(y.view('f2')-d).astype('f2').view('u2')),'subtraction')
        stats['failed_subtraction']+=int(np.count_nonzero(sub!=q))
        stats['failed_snap']+=int(np.count_nonzero(snap!=q))
        stats['energy']+=squares(d)
        stats['aliases']+=int(np.count_nonzero(m>1))
        stats['peak_alias']=max(stats['peak_alias'],int(m.max()))
        stats['peak_shift']=max(stats['peak_shift'],float(abs(d).max()))
        for i in np.flatnonzero((m>1).any(1)):
            proof.append(dict(row=sl.start+int(i),**certificate(y[i],free[i],m[i])))
        baseline=np.sort(y,axis=1)
        target=q.view('f2').astype('f8')+d
        for k in METHODS:
            z=records[k]
            if 'rejected' in z:continue
            try:u=tile(q,d,k,False,external if k=='external' else None)
            except Capacity as e:
                records[k]=dict(rejected=sl.start,cause=str(e))
                continue
            receivers[k].update(u)
            z['changed']+=int(np.count_nonzero(u!=y))
            z['rows_changed']+=int((u!=y).any(1).sum())
            z['upper']+=int(np.count_nonzero((u>>1)!=(y>>1)))
            z['largest']=max(z['largest'],gap(y,u))
            z['histogram']+=int((np.sort(u,axis=1)!=baseline).any(1).sum())
            val=u.view('f2').astype('f8')
            z['disturbance']+=squares(val-y.view('f2'))
            z['error']+=squares(val-target)
            if k in ('straight','pairs','phase','external'):
                need(z['upper']==z['histogram']==0,'row preservation')
            if k!='scalar':need(z['upper']==0,'high bits')
    stats['information_bits']=sum(r['bits'] for r in proof)
    stats['independent_row_bytes']=sum((r['bits']+7)//8 for r in proof)
    stats['joint_bytes']=len(external.finish())
    need(stats['information_bits']==external.idx,'index cost')
    for name,v in records.items():
        if 'rejected' in v:continue
        v['sha']=receivers[name].hexdigest()
    return dict(stats=stats,arms=records,certificates=proof,audit_s=time.perf_counter()-tic)
