"""No pruning, no native search code, and no stored target needed to recompute a program's action."""
import hashlib
import numpy as np
M=1<<14
def check(flag,what):
    if not flag:raise ValueError(what)
def ndiv(x,y):
    z=np.abs(x)
    quot,rem=np.divmod(z,y)
    return np.where(x<0,-1,1)*(quot+(2*rem>=y))
def pivot(x,y,i):
    return (np.select((i==0,i==1,i==2),(x,-y,-x),y),
            np.select((i==0,i==1,i==2),(y,x,-y),-x))
def lift(x,y,j):
    beta=ndiv(2*j*M*M,M*M+j*j)
    u=x-ndiv(j*y,M)
    v=y+ndiv(beta*u,M)
    a=u-ndiv(j*v,M)
    valid=((u>=-32768)&(u<=32767)&(v>=-32768)&(v<=32767)&(a>=-32768)&(a<=32767))
    return a,v,valid
def brute(pair,target):
    x,y=map(int,pair)
    a,b=map(int,target)
    j=np.arange(-M,M+1,dtype='i8')
    # All 32769 parameters and all sixteen right-angle choices, including negative partners.
    best=2**62
    for i in range(4):
        u,v,ok=lift(x,y,j)
        w,z=u,v
        for k in range(4):
            mask=ok & (w>=-32768)&(w<=32767)&(z>=-32768)&(z<=32767)
            if mask.any():
                val=int(((w-a)**2+(z-b)**2)[mask].min())
                best=min(val,best)
                if i==k==0:plain=val
            w,z=-z,w
        x,y=-y,x
    return plain,best
def indices(q,target):
    start=q.reshape(-1,2).astype('i8')
    end=target.reshape(-1,2).astype('i8')
    energy=(start*start).sum(1)
    d=((start-end)**2).sum(1)
    n=len(start)
    chosen=[0,n-1,int(np.argmax(energy)),int(np.argmin(energy)),int(np.argmax(d))]
    # Resolve collisions deterministically, without consulting the search.
    return list(dict.fromkeys(chosen+[n//2,2*n//3,n//3,1,2,3,4,5]))[:6]

def render(q,words,nibbles):
    j=words.astype('i8')
    if nibbles is None:fields=np.zeros(len(j),dtype='u1')
    else:fields=np.column_stack((nibbles%16,nibbles//16)).reshape(-1)
    u,v=q.reshape(-1,2).T.astype('i8')
    u,v=pivot(u,v,fields//4)
    x,y,valid=lift(u,v,j)
    x,y=pivot(x,y,fields%4)
    check(valid.all() and min(x.min(),y.min())>=-32768 and max(x.max(),y.max())<=32767,'bad witness')
    return np.stack((x,y),1).reshape(q.shape).astype('<i2')

def verify_rows(q,w,j,r,errors,indices):
    samples=[]
    h=hashlib.sha256()
    hits=changed=0
    for start in range(0,len(q),64):
        sl=slice(start,start+64)
        beg=start*q.shape[1]//2
        end=beg+q[sl].size//2
        z=render(q[sl],j[beg:end],r[beg//2:end//2] if r is not None else None)
        h.update(z)
        cost=((z.astype('i8')-w[sl])**2).reshape(len(z),-1,2).sum(2)
        check(np.array_equal(cost.sum(1),errors[sl]),'disagreement about an objective')
        hits+=int((cost==0).sum())
        changed+=int((z!=q[sl]).sum())
        for i in indices:
            if beg<=i<end:samples.append([i,int(cost.ravel()[i-beg])])
    # The caller appends the scales after all code bytes.
    return dict(exact_pairs=hits,changed=changed,sample=sorted(samples)),h

def oracle_check(q,w,plain,broad,nibbles,errors):
    keys=indices(q,w)
    check(len(keys)==6,'sample length')
    left,h1=verify_rows(q,w,plain,None,errors[:,0],keys)
    right,h2=verify_rows(q,w,broad,nibbles,errors[:,1],keys)
    for i in keys:
        best=brute(q.reshape(-1,2)[i],w.reshape(-1,2)[i])
        check((dict(left['sample'])[i],dict(right['sample'])[i])==best,'exhaustive mismatch')
    return ((left,h1),(right,h2))
