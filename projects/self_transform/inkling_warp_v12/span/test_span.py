"""Brute force, recover a planted map, and check each of the four pair conventions."""
from span import *


def test():
    f=kernel(WORK/'cover.so')
    rng=np.random.default_rng(21001)
    tab=lut()
    full=0
    for axis in range(4):
        idx=np.concatenate([np.concatenate(columns(axis,j)) for j in range(192)])
        need(np.array_equal(np.sort(idx),np.where(np.arange(3072)%384<256)[0]),'coverage')
        for i in range(8):
            w=rng.integers(-5100000,5100001,(4,3072)).astype('f4')/np.float32(GRID)
            target=rng.integers(-18000,18001,w.shape,dtype=np.int32)
            band=(i*19+axis)%192
            a,b=columns(axis,band)
            w[1,a[:-1]]=np.float32(.01)
            w[2,b]=-0.
            if i==0:target.fill(0)
            if i==1:target.fill(1<<20)
            slow=one(f,w,target,axis,band,6,False)
            fast=one(f,w,target,axis,band,6,True)
            need(all(fast[k]==slow[k] for k in CODE[:8]),'prune')
            witness(w,target,axis,band,fast,tab)
            full+=1
    # Compare against 16,777,216 literal choices with no shortcuts.
    for tag in (0,1):
        w=rng.integers(-100000,100001,(2,3072)).astype('f4')/np.float32(GRID)
        target=rng.integers(-5000,5001,w.shape,dtype=np.int32)
        if tag:
            a,b=columns(1,19)
            x,y=[(w[:,z]*GRID).astype('i8') for z in (a,b)]
            rn=lambda z:np.sign(z)*((abs(z)+8192)//16384)
            t=-128*16
            den=16384**2+t*t
            s=-((2*abs(t)*16384**2+den//2)//den)
            xx=x-rn(t*y)
            yy=y+rn(s*xx)
            xx-=rn(t*yy)
            xx+=rn(tab[((yy+512)//1024)%1024]*127*256)
            yy+=rn(tab[((xx+512)//1024)%1024]*-117*256)
            target[:,a]=xx-x+55
            target[:,b]=yy-y-600
        for radius in (128,):
            fast=one(f,w,target,1,19,radius,True)
            slow=one(f,w,target,1,19,radius,False)
            need(all(fast[k]==slow[k] for k in CODE[:8]),'all angles')
            witness(w,target,1,19,fast,tab)
            need(slow['eval_q']==256**3,'complete enumeration')
            if tag:need(fast['best']==0 and fast['offset']>0,'planted recovery')
            print(dict(radius=radius,routine=full,best=fast,full=slow['eval_q']))


if __name__=='__main__':test()
