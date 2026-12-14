"""Finite back-training on rank planes of a real low-rank change.

X,Y are the active slot factors with shape h by k and k by w. Solve
both sides of a two-component regression against the residual with
this block removed. Each alternative gets the same number of vector
encodes and scores every candidate against the decoded field.
"""
from math import pi
import cmath,hashlib
import numpy as np
import fit_budget as controls
from path_dp import require
import pt_fit as path

METHODS=('continue','pair','phase','random','shear','general')
RELAX=(1.,.5,1.5)
PASSES=6
SMALL=1.e-12


def energy(x):
    return float(np.square(x).sum())


def balance(x,y):
    s=np.sqrt(np.linalg.norm(y,axis=1)/np.linalg.norm(x,axis=0))
    require(np.all((s>0)&np.isfinite(s)),'degenerate balancing')
    return x*s,y/s[:,None]


def full(x):
    eig=np.linalg.eigvalsh(x.T@x)
    return eig[0]>SMALL*eig[-1] and eig[-1]>0


def rotation(angle):
    c=cmath.exp(1j*angle)
    return np.array([[c.real,c.imag],[-c.imag,c.real]])


def moment(x,y):
    # For z=(a+ib), a^4+b^4 = (3|z|^4+Re(z^4))/4.
    def z(u):
        v=u[:,0]+1j*u[:,1]
        return (v**4).sum()/energy(u)**2
    return z(x)+z(y.T)


def whitening(x):
    e,r=np.linalg.eigh(x.T@x)
    require(e.min()>SMALL*e.max(),'degenerate polar')
    return (r*(e**-.5))@r.T


def axes(x,y,method,nonce):
    if method in ('phase','random'):
        if method=='phase':a=-cmath.phase(moment(x,y))/4
        else:
            u=int.from_bytes(hashlib.sha256(nonce.encode()).digest()[:4],'little')
            a=(u/2**32-.5)*pi/2
        return [rotation(a),rotation(a+pi/4)]
    if method=='shear':
        def c(v):
            return float(np.clip(v[:,0]@v[:,1]/energy(v[:,0]),-1,1))
        return [np.array([[1.,-c(x)],[0.,1.]]),np.array([[1.,0.],[c(y.T),1.]])]
    require(method=='general','unknown basis')
    return [whitening(x),np.linalg.inv(whitening(y.T)).T]


def exact(x,y,p,q):
    # QR projects the product error onto a 2k by 2k matrix without
    # subtracting nearly identical squared norms or forming a full change.
    a=np.linalg.qr(np.column_stack((x,p)),mode='r')
    b=np.linalg.qr(np.vstack((y,-q)).T,mode='r')
    rel=np.sqrt(energy(a@b.T)/energy(a[:,:2]@b[:,:2].T))
    require(np.isfinite(rel) and rel<1.e-10,'changed unquantized field')
    return float(rel)


def alternatives(x,y,a,b,method,nonce,stats):
    if method=='pair':
        return [(a+r*(x-a),b+r*(y-b)) for r in RELAX]
    out=[(x,y)]
    for r in axes(x,y,method,nonce):
        u,v=x@r,np.linalg.inv(r)@y
        if method in ('shear','general'):u,v=balance(u,v)
        stats['max_relative']=max(stats['max_relative'],exact(x,y,u,v))
        stats['checked']+=1
        out.append((u,v))
    return out


def fit_error(u,v,a,b):
    return float(controls.errsq(u,v,a,b))


def residual(u,v,a,b,ids):
    # Store the residual *factors* only.
    rest=[j for j in range(len(b)) if j not in ids]
    return np.column_stack((u,-a[:,rest])),np.vstack((v,b[rest]))


def apply_one(u,v,a,b,i,source,book,stats):
    r=source[0].bits
    left,right=source
    z=b[i]
    require(energy(z)>0,'zero right')
    target=(u@(v@z)-a@(b@z))/energy(z)+a[:,i]
    win=0
    eta=controls.sse(target,a[:,i])
    old=a[:,i].copy()
    for j,h in enumerate(RELAX,1):
        f=path.fit(old+h*(target-old),r,book)
        stats['calls'][r-1]+=1
        val=f.value()
        e=controls.sse(target,val)
        if e<eta:
            a[:,i]=val
            left=f;win=j;eta=e
    stats['one'][win]+=1
    z=a[:,i]
    require(energy(z)>0,'zero left')
    target=((z@u)@v-(z@a)@b)/energy(z)+b[i]
    win=0
    eta=controls.sse(target,b[i])
    old=b[i].copy()
    for j,h in enumerate(RELAX,1):
        f=path.fit(old+h*(target-old),r,book)
        stats['calls'][r-1]+=1
        val=f.value()
        e=controls.sse(target,val)
        if e<eta:
            b[i]=val
            right=f;win=j;eta=e
    stats['one'][win]+=1
    return left,right


def apply_two(u,v,a,b,ids,terms,book,method,nonce,stats):
    x0,y0=a[:,ids],b[ids]
    r,s=residual(u,v,a,b,ids)
    def fallback():
        stats['fallback']+=1
        for j in ids:
            terms[j]=apply_one(u,v,a,b,j,terms[j],book,stats)
    if not full(y0.T):return fallback()
    x=(r@(s@y0.T))@np.linalg.inv(y0@y0.T)
    if not full(x):return fallback()
    y=np.linalg.inv(x.T@x)@((x.T@r)@s)
    if not full(y.T):return fallback()
    x,y=balance(x,y)
    best=fit_error(r,s,x0,y0)
    win=0
    for j,(p,q) in enumerate(alternatives(x,y,x0,y0,method,nonce,stats),1):
        tmp=[]
        for k,i in enumerate(ids):
            rate=terms[i][0].bits
            tmp.append((path.fit(p[:,k],rate,book),path.fit(q[k],rate,book)))
            stats['calls'][rate-1]+=2
        ca,cb=controls.factors(tmp)
        loss=fit_error(r,s,ca,cb)
        if loss<best:
            best=loss;win=j
            a[:,ids]=ca
            b[ids]=cb
            for k,i in enumerate(ids):terms[i]=tmp[k]
    stats['pair'][win]+=1


def solve(u,v,terms,angle,book,method,site,index):
    require(method in METHODS and all(x.bits==y.bits for x,y in terms),'schema')
    terms=list(terms)
    a,b=controls.factors(terms)
    a=np.require(a,dtype='f8',requirements='C')
    b=np.require(b,dtype='f8',requirements='C')
    v=np.ascontiguousarray(controls.rotate(v,angle),dtype='f8')
    u=np.ascontiguousarray(u,dtype='f8')
    n=len(terms)
    stats=dict(calls=[0]*6,one=[0]*4,pair=[0]*4,checked=0,max_relative=0.,fallback=0,
               losses=[fit_error(u,v,a,b)],rates=[int(p.bits) for p,_ in terms])
    for z in range(PASSES):
        ids=[(j+z)%n for j in range(n)]
        for j in range(0,n,2):
            ij=ids[j:j+2]
            if len(ij)==1 or method=='continue':
                for i in ij:terms[i]=apply_one(u,v,a,b,i,terms[i],book,stats)
            else:
                apply_two(u,v,a,b,ij,terms,book,method,f'{site}/{index}/{z}/{j}',stats)
        err=fit_error(u,v,a,b)
        old=stats['losses'][-1]
        require(0<=err<=old+1.e-11*max(old,1.e-40),'optimizer increased loss')
        stats['losses'].append(err)
    ca,cb=controls.factors(terms)
    require(np.array_equal(a,ca) and np.array_equal(b,cb),'factor drift')
    require(sum(stats['calls'])==n*2*3*PASSES,'unequal budget')
    return terms,stats
