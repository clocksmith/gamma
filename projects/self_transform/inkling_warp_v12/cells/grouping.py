"""Optimize the two index vectors of the cell representation and the two-bit baseline."""
from __future__ import annotations
import numpy as np
from handoff import need
H,W=2304,3072
AXES=('sibling','cross','split','adjacent')


def axes(i):
    need(type(i)==int and 0<=i<4,'layout')
    j=np.arange(W//2)
    if i>=2:
        a=(j//64)*128 + (1 if i==2 else 2)*(j%64)
        b=a+(64 if i==2 else 1)
    else:
        h,d=j//128,j%128
        a=np.where(h<8,h*384,((h-8)*2)*384+256)+d
        b=np.where(h<8,(h^i)*384+128,((h-8)*2+1)*384+256)+d
    need(np.array_equal(np.sort(np.r_[a,b]),np.arange(W)),'bijection')
    return a,b


def centroid(x,ix,m):
    total=np.zeros((m,x.shape[1]))
    np.add.at(total,ix,x)
    k=np.bincount(ix,minlength=m)
    return total/np.maximum(k,1)[:,None],k


def assign(x,c):
    return np.argmin((c*c).sum(1)-2*x@c.T,1)


def init(x,m,rng):
    c=np.empty((m,x.shape[1]))
    cur=np.full(len(x),np.inf)
    for k in range(m):
        j=(rng.choice(len(x),p=cur/cur.sum()) if k and cur.sum() else rng.integers(len(x)))
        c[k]=x[j]
        cur=np.minimum(cur,((x-c[k])**2).sum(1))
    lab=assign(x,c)
    for _ in range(32):
        c,_=centroid(x,lab,m)
        y=assign(x,c)
        if np.array_equal(lab,y):break
        lab=y
    return lab


def approximate(B,Z,r,c,m):
    # Z combines columns x and y in a pair. Find the means in each cell.
    b,n=centroid(B,r,4)
    z,h=centroid(Z,c,m)
    k=B.shape[1]
    v=(b@z.reshape(m*2,k).T).reshape(4,m,2)
    return float((((v*v).sum(2)@h)*n).sum()),v,b,n,z,h


def partition(A,B,site,axis,m):
    need(A.shape[0]==B.shape[1] and m in (8,10),'factor dims')
    a,b=axes(axis)
    Z=np.column_stack((A[:,a].T,A[:,b].T))
    k=B.shape[1]
    F=B@np.linalg.qr(A.T,mode='r').T
    C=(Z.reshape(-1,k)@np.linalg.qr(B,mode='r').T).reshape(W//2,2*k)
    denom=(F*F).sum()
    need(denom>0 and abs((C*C).sum()-denom)<1e-9*denom,'metric')
    best=-1.
    notes=[]
    for j in range(4):
        rng=np.random.Generator(np.random.PCG64(2180000+1000*site+100*axis+5*m+j))
        r=init(F,4,rng)
        c=init(C,m,rng)
        total,v,mu,n,nu,h=approximate(B,Z,r,c,m)
        hist=[total/denom]
        for _ in range(24):
            # For each row, weighted distance to the two-component means for each column class.
            weight=np.sqrt(h).repeat(2)
            newr=assign((B@nu.reshape(-1,k).T)*weight,v.reshape(4,-1)*weight)
            prev_r=np.array_equal(r,newr)
            r=newr
            _,v,mu,n,nu,h=approximate(B,Z,r,c,m)
            weight=np.sqrt(n).repeat(2)
            feats=(Z.reshape(-1,k)@mu.T).reshape(-1,2,4).transpose(0,2,1).reshape(-1,8)
            newc=assign(feats*weight,v.transpose(1,0,2).reshape(m,-1)*weight)
            prev_c=np.array_equal(c,newc)
            c=newc
            total,v,mu,n,nu,h=approximate(B,Z,r,c,m)
            hist.append(total/denom)
            need(hist[-1]>=hist[-2]-1e-10,'loss')
            if prev_r and prev_c:break
        if hist[-1]>best:
            best=hist[-1]
            res=r,c,v,j
        notes.append(hist)
    r,c,v,j=res
    return r,c,dict(k=j,history=notes,free=best)


def initial(z):
    mag=np.abs(z)
    sc=np.sqrt(np.mean(mag**2))*.5
    for _ in range(6):
        groups=np.where(mag>2*sc,3.,1.)
        sc=(mag@groups)/(groups@groups)
    sc=float(np.float16(sc))
    return sc*np.where(z<0,-1.,1.)*np.where(mag>2*sc,3.,1.)


def response(z):
    # For each possible number h of large magnitudes, maximize the
    # inner product at fixed squared norm. Compare both adjacent f16 scales.
    mag=np.abs(z)
    prefix=np.r_[0.,np.cumsum(np.sort(mag)[::-1])]
    dot=prefix[-1]+2*prefix
    length=len(z)+8*np.arange(len(z)+1)
    mid=(dot/length).astype(np.float16)
    scales=np.stack((mid,np.nextafter(mid,np.float16(0)),np.nextafter(mid,np.float16(np.inf)))).astype('f8')
    gains=(2*dot-length*scales)*scales
    sc=scales.flat[np.argmax(gains)]
    return np.where(z<0,-sc,sc)*np.where(mag>2*sc,3.,1.)


def refine(A,B):
    qb,rb=np.linalg.qr(B,mode='reduced')
    qa,ra=np.linalg.qr(A.T,mode='reduced')
    u,s,vt=np.linalg.svd(rb@ra.T)
    b=initial(qb@u[:,0]*np.sqrt(s[0]))
    a=initial(qa@vt[0,:]*np.sqrt(s[0]))
    values=[]
    best=-np.inf
    for i in range(33):
        g=(2*((b@B)@(A@a))-(a@a)*(b@b))/(s@s)
        if g>best:
            best=g
            hit=i,a,b
        values.append(float(g))
        if i<32:
            b=response((B@(A@a))/(a@a))
            a=response(((b@B)@A)/(b@b))
    need(min(np.diff(values))>=-1.e-11,'bit refit')
    return dict(values=values,iteration=hit[0],rank_one=float(s[0]**2/(s@s))),hit[1],hit[2]
