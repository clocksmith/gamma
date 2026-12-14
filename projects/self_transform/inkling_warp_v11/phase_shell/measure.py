"""Finite counts and calibration on the declared 64 starting rows. No prompts."""
import json,sys,os,time,resource
from pathlib import Path
from math import sqrt,isqrt
import numpy as np
from shell import Orbit,need,digest,fp,units,TOP,WIDTH,ROWS,DC
import carrier

def statistics(bits):
    start=time.perf_counter()
    o=Orbit(bits)
    z=Orbit(bits,cutoff=(o.rad2,o.packed.tobytes()))
    need(np.array_equal(z.pref,o.pref),'serial table')
    R=1/256
    def amounts(addr,mode):
        x,y=o.canonical(addr,mode)
        x=fp(x).astype('f8');y=fp(y).astype('f8')
        if mode=='phase':return np.hypot(x,y)/(sqrt(2)*R)
        return np.minimum(x,y)/R
    # Rank order and all possible phase instructions. No quadratic-size table.
    out={k:[0,1,0] for k in ['phase','scalar','sign']}
    n=1<<bits
    for l in range(0,n,1<<18):
        v=np.arange(l,min(l+(1<<18),n),dtype='<u4')
        for name,a in out.items():
            q=amounts(v,name)
            a[0]+=float(q.sum())/n
            a[1]=min(float(q.min()),a[1])
            a[2]=max(float(q.max()),a[2])
        for j in range(4):
            turn=np.full(v.size,j,dtype='u1')
            w=o.encode(v,turn)
            got,k=z.decode(w)
            need(np.array_equal(got,v) and np.array_equal(k,turn),'all positions')
            if j==0:
                first=prev=w
                continue
            q=prev[:,::-1].copy()
            q[:,0]^=32768
            need(np.array_equal(w,q),'bit-level rotation')
            if j==3:
                u=w[:,::-1].copy()
                u[:,0]^=32768
                need(np.array_equal(u,first),'full orbit')
            prev=w
    edges=np.where(np.diff(o.pref)>0)[0]
    limit=[]
    for x in edges:
        y=TOP-int(o.pref[x+1]-o.pref[x])
        sq=units(int(x))**2+units(y)**2
        if sq==o.rad2:limit.append([int(x),y])
    need(limit and abs(out['phase'][1]-sqrt(o.rad2/2)*2**-125)<1e-15,'smallest')
    return dict(bits=bits,states=n,measure=out,rad2=str(o.rad2),cut=limit,tests=4*n,
         packed=o.packed.nbytes,table=o.packed.tobytes().hex(),expanded=o.pref.nbytes,
         ratio=out['phase'][0]/out['scalar'][0],min_ratio=out['phase'][1]/out['scalar'][1],
         seconds=time.perf_counter()-start),o

def highest(t,k,q):
    # Top k scores. Only used for free, ideal state assignment.
    best=np.zeros(k)
    for first in range(0,q.size,1<<19):
        z=np.arange(first,min(first+(1<<19),q.size),dtype='<u4')
        a,b=q.canonical(z,'phase')
        v=np.hypot(fp(a).astype('f8'),fp(b).astype('f8'))*256/sqrt(2)
        w=np.concatenate((v,best))
        best=np.partition(w,len(w)-k)[-k:]
    ranks=np.arange(1,k+1)
    signed=fp((TOP-np.ceil(np.sqrt(ranks))).astype('<u2')).astype('f8')*256
    return float(best[np.argsort(-best)]@t),float(signed@t)

def actual(o,pipe):
    if pipe:
        a=sys.stdin.buffer.read(ROWS*WIDTH*2+1)
        need(len(a)==ROWS*WIDTH*2)
        x=np.frombuffer(a,dtype='<u2').reshape(ROWS,WIDTH)
    else:
        from calibrate import read
        x=read(Path(os.environ['MODEL']))
    root=json.loads(Path('../fold/initial.json').read_bytes())['initial']
    need(digest(x)==root,'pinned rows')
    ok=[];bad=[]
    for j in range(ROWS):
        try:_,used=carrier.convert(x[j:j+1])
        except ValueError as err:bad.append((j,str(err)))
        else:ok.append([j,int(used[0])])
    result=dict(start=root,exp_bits=ok,rejected=bad,words=x.size,slot=carrier.ROW)
    from reference import reference
    if bad:
        reference(x.tolist(),result,o.packed.tobytes().hex())
        return result
    stream,sizes=carrier.convert(x)
    addr=carrier.spread(stream)
    counts=np.unique(addr,return_counts=True)[1]
    t=np.sort(counts.astype('f8'))[::-1]/addr.size
    a,b=highest(t,len(t),o)
    ok={}
    for name in ('phase','sign','scalar'):
        s0,s1=o.canonical(addr,name)
        x0,x1=fp(s0).astype('f8'),fp(s1).astype('f8')
        amp=(np.hypot(x0,x1)/sqrt(2) if name=='phase' else np.minimum(x0,x1))*256
        for j in range(4):
            k=np.full(addr.shape,j,'u1')
            w=o.encode(addr,k,name)
            got,s=o.decode(w,name)
            z,measured=carrier.convert(carrier.collect(got),True)
            need(np.array_equal(k,s) and digest(z)==root and np.array_equal(sizes,measured),'full round trip')
        ok[name]=[float(amp.mean()),float(amp.min()),float(amp.max())]
    result.update(distinct=len(counts),frequencies=sorted([int(n),int((counts==n).sum())] for n in set(counts.tolist())),
                  ideal_phase=a,ideal_sign=b,observed=ok,empirical=ok['phase'][0]/b,
                  hash=digest(stream),state_hash=digest(addr),recovered=12)
    reference(x.tolist(),result,o.packed.tobytes().hex())
    return result

def measure(pipe):
    start=time.perf_counter()
    rows=[]
    for b in (22,24,26):
        print('checking full choice alphabet',b,file=sys.stderr,flush=True)
        r,o=statistics(b)
        rows.append(r)
        if b==22:active=o
    print('checking real starting rows',file=sys.stderr,flush=True)
    a=actual(active,pipe)
    elapsed=time.perf_counter()-start
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    need(elapsed<1800 and rss<5*2**30,'resources')
    return dict(ceiling=TOP,summary=rows,actual=a,rss=rss,elapsed_s=elapsed,
                hundred_uniform=rows[0]['ratio']>=100,
                hundred_observed=None if a['rejected'] else a['empirical']>=100,
                python=sys.version,numpy=np.__version__)

if __name__=='__main__':
    need(sys.argv[1:] in ([],['--pipe']))
    print(json.dumps(measure(bool(sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
