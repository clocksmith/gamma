"""Second implementation using vector arrays. Used for offline testing only."""
from __future__ import annotations
import numpy as np
from program12 import GRID,LIMIT,CYCLE,sha
from handoff import need
from pathlib import Path


def rn(n,d=16384):
    return np.sign(n)*((abs(n)+d//2)//d)


def codes(x):
    need(np.isfinite(x).all() and x.dtype==np.float32,'nonfinite')
    valid=(abs(x)<2)&(x.view(np.uint32)!=0x80000000)
    p=np.where(valid,x,0.)*np.float32(GRID)
    z=p.astype('i8')
    return z,(valid&(p==z))


def pairs(i):
    if i<2:
        a=[(3*h,3*(h^i)+1) for h in range(8)]+[(6*h+2,6*h+5) for h in range(4)]
        idx=[(u*128+d,v*128+d) for u,v in a for d in range(128)]
    elif i==2:
        idx=[(x,x+64) for x in range(3072) if x&64==0]
    else:idx=[(x,x+1) for x in range(0,3072,2)]
    return np.array(idx).T


def lut():
    blob=Path('../lifts/cycle.inc').read_bytes()
    need(sha(blob).hex()==CYCLE,'cycle')
    return np.array([int(v) for v in blob.decode().split(',') if v.strip()],'i8')


def offline(w,z,sign=1,chunk=96):
    # Scratch arrays and original words visible ONLY to this reference.
    table=lut()
    a,b=pairs(z.axis)
    rows,cols,c=z.arrays()
    grid=np.empty_like(w)
    skip=0
    for j in range(0,len(w),chunk):
        sl=slice(j,min(j+chunk,len(w)))
        block=w[sl]
        r=rows[sl]
        coeff=c[r[:,None],cols[None,:]].astype('i8')
        t,p,q,dx,dy=np.moveaxis(coeff,2,0)
        dx=dx*(1<<z.shift)
        dy=dy*(1<<z.shift)
        x,m=codes(block[:,a])
        y,n=codes(block[:,b])
        ok=m&n
        shift=np.where(ok,1,0)
        skip+=int((~ok).sum())
        co=t if z.mode!=4 else q
        sine=rn(2*t*16384**2,16384**2+t*t) if z.mode!=4 else p
        def wave(i,g):return rn(g*table[((i+512)//1024)%1024],1024)
        if sign>0:
            x-=rn(t*y)
            y+=rn(sine*x)
            x-=rn(co*y)
            if z.mode in (2,3):
                x+=wave(y,p)
                y+=wave(x,q)
            x+=dx
            y+=dy
        else:
            x-=dx
            y-=dy
            if z.mode in (2,3):
                y-=wave(x,q)
                x-=wave(y,p)
            x+=rn(co*y)
            y-=rn(sine*x)
            x+=rn(t*y)
        need(np.max(np.maximum(abs(x),abs(y))*shift)<LIMIT,'overflow')
        grid[sl,a]=np.where(ok,x.astype('f4')/np.float32(GRID),block[:,a])
        grid[sl,b]=np.where(ok,y.astype('f4')/np.float32(GRID),block[:,b])
    return grid,skip


def describe(w,z,d):
    y,skip=offline(w,z)
    diff=(y.astype('f8')-w)*GRID
    loss=np.sum((d-diff)**2)
    return dict(cost=float(loss),skip=skip,moved=int(np.count_nonzero(diff)),
                image=sha(memoryview(y).cast('B')).hex(),
                movement=float((diff*diff).sum()))
