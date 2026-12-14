"""Preflight synthetic rows with a rare word at arbitrary positions against the scalar encoder."""
import hashlib,ctypes as c,json
import numpy as np
from owner import native,check

def run():
    fn=native()
    flag=c.c_int()
    base=np.arange(0x3f81,dtype='<u2')
    all_words=np.r_[base,base|32768]
    rng=np.random.default_rng(1291059)
    rng.shuffle(all_words)
    sha=hashlib.sha256()
    seen=edges=refusals=0
    most=0
    # Standard nonzero donor positions. Include powers of two.
    m=3072
    w=np.resize(np.array([0x3c00,0xbc00,0x3c01,0xbbcd],'<u2'),m)
    d=np.zeros(m,'<f4')
    pool=np.array([0.,-.0,.01,-.005,1.,-1.,.5,.25,2.**-149,-(2.**-14),2.**-23,2.**-25,
                   1.+2.**-11-1.,-2.**-6,2.**-12,2.**-13],'<f4')
    for i in range(0,len(all_words),7):
        x=w.copy()
        batch=all_words[i:i+7]
        picks=np.array([0,1,2,126,127,128,3071]) if i%3==0 else rng.choice(m,7,replace=False)
        picks=picks[:len(batch)]
        x[picks]=batch
        d.fill(0)
        d[picks]=rng.choice(pool,len(batch))
        for mode in [0,1]:
            status=fn.validate_row(x,d,mode,c.byref(flag))
            check(status==0,'synthetic '+str((i,mode,status)))
            sha.update(flag.value.to_bytes(4,'little'))
            most=max(most,flag.value)
        seen+=len(batch)
    for i in range(300):
        x=rng.integers(0x3baa,0x3df0,m,dtype='<u2')
        x[::2]|=32768
        wval=(x.astype('<u4')<<16).view('<f4')
        # Cancellation, exact and near half-way cases, a few deliberate
        # zero crossings next to the carrier boundary.
        d=-wval.copy() if i%4==0 else rng.uniform(-.004,.004,m).astype('<f4')
        if i%3==0:d=np.nextafter(d,np.float32(1.))
        if i%3==1:d=(wval/16.*np.float32(.0625)).astype('<f4')
        x[124:128]=[0,32768,1,32769]
        for mode in (0,1):
            code=fn.validate_row(x,d,mode,c.byref(flag))
            check(code in (0,1),'edge '+str((i,code)))
            if code==0:edges+=1
            else:refusals+=1
            sha.update(bytes([code]))
    x=np.zeros(m,dtype='<u2')
    for k in range(2):
        check(fn.validate_row(x,np.full(m,.5,'<f4'),k,c.byref(flag))==1,'refusal')
    check(seen==32514 and edges>=300 and most>60,'coverage')
    return dict(bits=fn.width_fast(),words=seen,valid_rows=edges,excluded=refusals+2,sha=sha.hexdigest(),
        max_bits=most,hot_bytes=fn.fast_bytes(),proof_bytes=fn.reference_bytes(),stream_bytes=fn.slices_bytes())

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
