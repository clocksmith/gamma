"""Independently enumerate all possible starts. Compare the C inverse to the table."""
import numpy as np
import hashlib,ctypes as c,json
from direct import library,check,Report,WIDTH
from control import nearest,ALPHABET

def rank(bits):
    neg=bits>=32768
    return np.where(neg,65535-bits,bits+32768).astype(int)


def render(column,d,f):
    s=np.where(d==0,column,column+d)
    if f==1:return (nearest(s).view('<u4')>>16).astype('<u2')
    return s.astype('<f2').view('<u2')


def challenge():
    api=library()
    h=hashlib.sha256()
    counts=[]
    rng=np.random.default_rng(65469)
    shifts=np.unique(np.array([0.,1.,-1.,-0.125,.125,1.0009765625/512]+[
        y for i in (-149,-133,-126,-40,-24,-17,-14,-11,-8,-4,-1)
        for y in (2.**i,-2.**i,np.nextafter(np.float32(2.**i),np.float32(0.)))],np.float32))
    # Every possible active finite word of magnitude <= 2, for each of these shifts.
    y=np.r_[np.arange(0x4000+1,dtype='<u2'),np.arange(0x8000,0xc000+1,dtype='<u2')]
    for fmt in (1,2):
        donor=collide=0
        for d in shifts:
            dest=render(ALPHABET,d,fmt)
            r=rank(dest)
            check(np.all(r[:-1]<=r[1:]),'finite order')
            row=rank(y)
            bottom=r.searchsorted(row&~1)
            size=r.searchsorted((row|1)+1)-bottom
            a=r.searchsorted(row)
            b=r.searchsorted(row,side='right')
            free=size==1
            expected=np.stack([np.where(free,bottom,a),np.where(free,1,b-a),free],1)
            observed=np.empty((len(y),3),'<u2')
            err=api.ranges(y,np.full(len(y),d,'<f4'),fmt,len(y),observed)
            check(err==0 and np.array_equal(expected,observed),'all ranges '+repr((d,fmt,err)))
            h.update(observed.tobytes())
            donor+=int(free.sum())
            collide+=int(((b-a)>1).sum())
        counts.append([fmt,donor,collide])
    refused=accepted=0
    for fmt in (1,2):
        for _ in range(12):
            x=ALPHABET.copy()
            rng.shuffle(x)
            x=x[:WIDTH].copy()
            w=(x.view('<u4')>>16).astype('<u2')
            d=rng.uniform(-.01,.01,WIDTH).astype('<f4')
            code=api.row_io(w,d,fmt,len(x),0)
            check(code==1 and np.array_equal(x.view('<u4'),w.astype('<u4')<<16),'capacity/write')
            refused+=1
        a=np.zeros(WIDTH,'<u2')
        a[::2]=32768
        b=a.copy()
        d=np.full(WIDTH,.25,'<f4')
        check(api.row_io(a,d,fmt,len(a),0)==1 and np.array_equal(a,b),'zeros alter on failure')
        refused+=1
        for _ in range(24):
            v=rng.uniform(-.016,.016,WIDTH).astype('<f4')
            w=(nearest(v).view('<u4')>>16).astype('<u2')
            d=rng.uniform(-.00006,.00006,WIDTH).astype('<f4')
            w[:4]=[0,32768,1,32769]
            b=w.copy()
            z=api.row_io(w,d,fmt,len(w),0)
            if z:
                check(z==1 and np.array_equal(w,b),'write despite failure')
                refused+=1
            else:
                check(api.row_io(w,d,fmt,len(w),1)==0 and np.array_equal(w,b),'source words')
                accepted+=1
            bad=d.copy()
            bad[-1]=np.nan
            check(api.row_io(w,bad,fmt,len(w),0)==1 and np.array_equal(w,b),'nan')
    check(accepted>=24,'weak challenge')
    return dict(starts=len(ALPHABET),shifts=len(shifts),queries=len(y)*2*len(shifts),counts=counts,sha=h.hexdigest(),
                refused=refused,accepted=accepted,malformed=48,record_bytes=api.record_bytes())


if __name__=='__main__':print(json.dumps(challenge(),sort_keys=True,indent=1))
