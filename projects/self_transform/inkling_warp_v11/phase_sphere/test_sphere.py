"""Adversarial synthetic rows only. Includes a Python-integer witness check."""
import math
import numpy as np
from field import (W,F,WORK,move,sha,signed,undo_signed,sorted_signs,
    observer_inverse,costs,freeze,transition)
from grade_sphere import below

def objective(r):
    return [int(lo)+(int(hi)<<64) for lo,hi in zip(r[:10:2],r[1:10:2],strict=True)]
def verify(q,d,y):
    original=list(map(int,q))
    current=list(map(int,y))
    step=list(map(int,d))
    target=[a*F+b for a,b in zip(original,step)]
    def value(a,b,t=None):
        energy=sum(x*x for x in a)
        dist=sum(v*v for v in b)
        if t is None:t=max(1,math.floor(math.sqrt(dist/energy)+.5)) if energy else 1
        k=[((2*v+t)//(2*t)) for v in b]
        return sum((c*F-v)**2 for c,v in zip(k,b))+(t-F)*F*(sum(c*c for c in k)-energy)
    free=value(original,target,F)
    row=max(free,value(original,target))
    pairs=max(row,sum(max(0,value(original[i:i+2],target[i:i+2])) for i in range(0,W,2)))
    x=[row,pairs,free,sum(v*v for v in step),sum((w*F-t)**2 for w,t in zip(current,target))]
    r=costs(q[None,:],d[None,:],y[None,:])[0]
    assert objective(r)==x,(objective(r),x)
    assert int(r[-1])==sum(a*a for a in current)
    assert int(r[-2])==sum(a*a for a in original)

def synthetic(n,rng):
    x=np.clip(np.rint(rng.normal(0,.035,size=(n,W))*(1<<19))/(1<<19),-.22,.22).astype(np.float32)
    raw=x.view(np.uint32)
    raw+=32768
    raw&=0xffff0000
    s=np.abs(x).max(1,keepdims=True)/16384
    q=np.floor(x/s+.5).astype(np.int16)
    s.flags.writeable=False
    return q,s

def refuses(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('accepted invalid request')

def main():
    assert WORK<2**20
    rng=np.random.default_rng(7317664)
    x,s=synthetic(96,rng)
    start=sha(x,s)
    for magnitude in (.5,2,15,150,600):
        d=np.rint(rng.normal(0,magnitude,size=x.shape)*F).astype(np.int64)
        d[:,:8]=np.array([0,1,-1,F//2,-F//2,F//2+1,F//2-1,-F//2-1])
        turn,receipt=move(x,d,s,3)
        ok=receipt[:,0]==0
        if not ok.all():print('declined',magnitude,np.unique(receipt[:,0],return_counts=True))
        assert ok.sum()>=90
        y=turn[ok]
        assert np.array_equal(np.sum(y.astype('i8')**2,axis=1),np.sum(x[ok].astype('i8')**2,axis=1))
        assert np.array_equal(observer_inverse(y,d[ok],s[ok]),x[ok])
        recovered,proof=move(y,d[ok],s[ok],4)
        assert not proof.any() and np.array_equal(recovered,x[ok])
        j=np.flatnonzero(ok)[0]
        verify(x[j],d[j],turn[j])
        z,b=move(x,d,s,0)
        assert not b.any() and np.array_equal(z,x+(d+F//2)//F)
        sig,raw=signed(x,d)
        assert np.array_equal(undo_signed(sig,raw),x)
        v=sorted_signs(x,d)
        assert np.array_equal(np.sort(np.abs(x)),np.sort(np.abs(v)))
        for a in (sig,v,z):verify(x[j],d[j],a[j])
        for mode in (1,2):
            got,rr=move(x,d,s,mode)
            if rr[j,0]==0:verify(x[j],d[j],got[j])
    q=np.zeros((1,W),np.int16)
    d=np.zeros(q.shape,np.int64)
    d[0,:4]=[F//2,-F//2,65536*F,-65536*F]
    verify(q[0],d[0],q[0])
    assert move(q,d,s[:1],3)[1][0,0]!=0
    q[0,0]=1
    assert move(q,d,s[:1],0)[1][0,0]==8
    verify(q[0],d[0],q[0])
    q.fill(-32768)
    d.fill(-65536*F)
    verify(q[0],d[0],q[0])
    for mult in (1,2,4):
        q.fill(mult)
        d.fill(F)
        assert move(q,d,s[:1],3)[1][0,0]!=0
    # Worst scale for the simple integer dual and the exact zero-length case.
    q.fill(0);q[0,0]=1;d.fill(65536*F)
    verify(q[0],d[0],q[0])
    d.fill(65536*F+1)
    refuses(lambda:move(q,d,s[:1],1))
    assert sha(x,s)==start
    def row():
        return freeze([(rng.normal(0,1,(96,5)),rng.normal(0,.00015,(5,W)))])
    a,b,c=row(),row(),row()
    a0=transition(x,s,(),a,start)
    ab=transition(x,s,a,a+b,a0['after'])
    abc=transition(x,s,a+b,a+b+c,ab['after'])
    bc=transition(x,s,a+b+c,b+c,abc['after'])
    transition(x,s,b+c,(),bc['after'],start)
    transition(x,s,(),b+c,start,bc['after'])
    transition(x,s,b+c,(),bc['after'],start)
    # Wrong update, inputs, target, or overflow on the last tile cannot change any word.
    refuses(lambda:transition(x,s,(),a,start,'0'*64))
    refuses(lambda:transition(x,s,(),b,'f'*64))
    refuses(lambda:transition(x,s,(),a*4,start))
    bad=np.zeros((96,1));bad[-1]=10.
    rejects=freeze([(bad,np.ones((1,W)))])
    refuses(lambda:transition(x,s,(),rejects,start))
    assert sha(x,s)==start
    assert below(dict(error=10000,lower=11000,rounding=1),'lower')
    assert not below(dict(error=10000,lower=10000,rounding=1),'lower')
    print('independent inverse, integer lower bounds, exact lengths, stack, ties and atomic refusals passed')

if __name__=='__main__':main()
