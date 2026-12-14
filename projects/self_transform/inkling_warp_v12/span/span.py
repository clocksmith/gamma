"""Exact search against nearest-grid targets. Independent verifier for all reported witnesses."""
from __future__ import annotations
import json,hashlib,os,sys,time,ctypes as c
from pathlib import Path
from fractions import Fraction
import numpy as np
from handoff import receive,need
from program12 import anchors,GRID,sha,PIN,CYCLE

SITES=(11,17,23)
AXES=('sibling','cross','split','adjacent')
WORK=Path(os.environ.get('WORK','.'))
REF={'teacher':'04fd823aac4fa1b35b1da55d99cef929c15cc0a4b712271498de262c8770e6a5',
     'rank4':'dc0a9eed82d8fb5c19af5310e4397aaef6465a3a78b2eec08460bbf66d16a8d1'}
CODE=('energy','offset','best','turn','p','q','active','skipped','eval_p','eval_q')


def kernel(path):
    f=c.CDLL(str(Path(path).resolve())).cover
    f.argtypes=[c.c_void_p,c.c_void_p,c.c_int,c.c_int,c.c_int,c.c_int,c.c_int,c.c_void_p]
    f.restype=c.c_int
    return f


def one(fn,w,t,axis,band,bits=128,prune=True):
    out=(c.c_int64*10)()
    need(w.flags.c_contiguous and t.flags.c_contiguous and w.dtype==np.float32 and t.dtype==np.int32 and
         w.shape==t.shape and w.shape[1]==3072,'input')
    rc=fn(w.ctypes.data,t.ctypes.data,len(w),axis,band,bits,int(prune),out)
    need(rc==0,'kernel input '+str(rc))
    return dict(zip(CODE,out,strict=True))


def columns(axis,band):
    g=band//24
    x=np.arange(128)
    d=x[24*x//128==band%24]
    if axis<2:return 384*g+d,384*(g^axis)+128+d
    low=384*g+128*(d//64)
    return (low+d%64,low+64+d%64) if axis==2 else (low+2*(d%64),low+2*(d%64)+1)


def lut():
    path=Path('cycle.inc')
    if not path.exists():path=Path('../lifts/cycle.inc')
    need(sha(path.read_bytes()).hex()==CYCLE,'table')
    return np.array([int(a) for a in path.read_text().split(',') if a.strip()],dtype=np.int64)


def witness(w,target,axis,band,r,table):
    x,y=columns(axis,band)
    def take(k):
        z=w[:,k].astype(np.float64)*GRID
        return z.astype(np.int64),(np.abs(z)<2*GRID)&(z==np.trunc(z))&((z!=0)|~np.signbit(z))
    a,v=take(x)
    b,u=take(y)
    valid=u&v
    need(int(valid.sum())==r['active'] and int((~valid).sum())==r['skipped'],'exclusions')
    dx=target[:,x].astype(np.int64)
    dy=target[:,y].astype(np.int64)
    need(int((dx**2+dy**2)[valid].sum())==r['energy'],'reference energy')
    def round14(z):
        return np.sign(z)*((np.abs(z)+8192)//16384)
    def sine(z,gain):
        return round14(256*gain*table[((z+512)//1024)%1024])
    t=r['turn']*16
    denom=16384**2+t*t
    s=int(np.sign(t))*((2*abs(t)*16384**2+denom//2)//denom)
    xx=a-round14(t*b)
    yy=b+round14(s*xx)
    xx=xx-round14(t*yy)
    xx=xx+sine(yy,r['p'])
    yy=yy+sine(xx,r['q'])
    def min_loss(z):
        # Pairwise variance identity instead of subtracting second moments.
        total=np.zeros(len(w),dtype=np.int64)
        for j in range(z.shape[1]):
            for k in range(j):
                total+=(z[:,j]-z[:,k])**2*(valid[:,j]&valid[:,k])
        mult=60//valid.sum(1).clip(min=1)
        return int(np.sum(total*mult))
    need(min_loss(dx)+min_loss(dy)==r['offset'],'offset')
    need(min_loss(a+dx-xx)+min_loss(b+dy-yy)==r['best'],'phase')
    need(0<=r['best']<=r['offset']<=60*r['energy'],'nesting')


def pack(name):
    raw=(WORK/('teacher.f32' if name=='teacher' else 'rank4.bin')).read_bytes()
    need(sha(raw).hex()==REF[name],'adapter')
    rank=32 if name=='teacher' else 4
    if name=='rank4':
        need(sha(raw[:-32])==raw[-32:] and raw[:4]==b'LR12' and raw[8:16]==PIN[:8],'frame')
        raw=raw[16:-32]
    all_q=np.frombuffer(raw,dtype='<f4').reshape(3,-1)
    need(np.isfinite(all_q).all() and np.max(np.abs(all_q))<=.1,'factor norm')
    for k,q in zip(SITES,all_q,strict=True):
        yield k,q[:rank*3072].reshape(rank,3072).astype('f8'),q[rank*3072:].reshape(2304,rank).astype('f8')


def exact_target(a,b):
    v=(b@a)*GRID
    need(a.shape[0]<=32 and v.shape==(2304,3072),'shape')
    near=np.rint(v)
    # At most 32 products of two F32 values promoted to FP64. Use exact
    # rationals for any entry within 0.00001 grid unit of the midpoint.
    trouble=np.argwhere(np.abs(v-near)>=.49999)
    for r,k in trouble:
        z=sum(Fraction(float(p))*Fraction(float(q)) for p,q in zip(b[r],a[:,k],strict=True))*GRID
        near[r,k]=round(z)
    need(abs(near).max()<=1<<20,'change norm')
    return v,near.astype(np.int32),len(trouble)


def approximations(a,b,v):
    # Exact singular spectrum of the real factor product up to double precision.
    qb,rb=np.linalg.qr(b,mode='reduced')
    qa,ra=np.linalg.qr(a.T,mode='reduced')
    u,s,vt=np.linalg.svd(rb@ra.T)
    l=qb@u[:,0]*np.sqrt(s[0])
    r=qa@vt[0,:]*np.sqrt(s[0])
    def two(z):
        mag=np.abs(z)
        sc=np.sqrt(np.mean(mag**2))*.5
        for _ in range(6):
            groups=np.where(mag>2*sc,3.,1.)
            sc=(mag@groups)/(groups@groups)
        sc=float(np.float16(sc))
        return sc*np.where(z<0,-1.,1.)*np.where(mag>2*sc,3.,1.)
    need(abs(np.sum(v*v)-sum(s*s)*GRID**2)<1.e-9*np.sum(v*v),'singular values')
    q=two(l)[:,None]*two(r)[None,:]*GRID
    return dict(rank1=float(s[0]**2/sum(s*s)),rank4=float(sum(s[:4]**2)/sum(s*s)),
                q2=1.-float(np.sum((v-q)**2)/np.sum(v*v)),bytes=4092)


def measure(fn,w,t,axis,table):
    start=time.perf_counter()
    report=[]
    for i in range(192):
        q=one(fn,w,t,axis,i)
        witness(w,t,axis,i,q,table)
        report.append([q[k] for k in CODE])
    return dict(bands=report,seconds=time.perf_counter()-start)


def main():
    fn=kernel(WORK/'cover.so')
    table=lut()
    src=Path(sys.argv[1])
    ref=json.loads(src.read_bytes())
    weights=receive(sys.stdin.buffer,ref)
    need(anchors(weights)==ref['sha'],'model')
    for name in ('teacher','rank4'):
        for k,a,b in pack(name):
            v,t,n=exact_target(a,b)
            note=dict(source=name,key=k,grid=int(np.sum(t.astype('i8')**2)),energy=float(np.sum(v*v)),
                rounding=float(np.sum((v-t)**2)),ties_checked=n,bytes_sha=sha(memoryview(t).cast('B')).hex(),
                options=approximations(a,b,v))
            for axis,label in enumerate(AXES):
                report=measure(fn,weights[k],t,axis,table)
                print(json.dumps(dict(**note,layout=label,**report),allow_nan=False,separators=(',',':')),flush=True)
                print(name,k,label,round(report['seconds'],2),file=sys.stderr,flush=True)


if __name__=='__main__':main()
