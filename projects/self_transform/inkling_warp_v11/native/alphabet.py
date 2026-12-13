"""Exhaust the finite shifted alphabet before using any real weight."""
import json
import numpy as np
HIGH=0x3400  # 1/4
def alphabet():
    a=np.r_[0:256,256:512:2,512:1024:4,1024:31744:8]
    assert len(a)==4352
    with np.errstate(over='ignore',invalid='ignore'):
        bits=np.arange(65536,dtype=np.uint32)<<16
        values=bits.view(np.float32).astype(np.float16)
    finite=np.isfinite(values)
    raw=np.unique(values[finite].view(np.uint16))
    assert np.array_equal(raw,np.r_[a,0x8000+a])
    return a
def rank(x):
    bits=x.astype(np.float16).view(np.uint16).astype(np.int32)
    return np.where(bits<32768,bits,32767-bits)
def rows(d,x):
    # Exact for these purposes. When the exponents are far apart the small
    # operand cannot move a representable FP16 number to a rounding midpoint.
    i=np.arange(4352,dtype=np.int32)
    shift=d.astype(np.uint16).view(np.float16).astype(np.float64)
    pos=rank(shift+x)
    neg=rank(shift-x)
    neg[:,0]=d[:,0]
    n=np.minimum(neg,d-1-i)
    p=np.maximum(pos,d+i)
    return n,p
def run():
    a=alphabet()
    x=a.astype(np.uint16).view(np.float16).astype(np.float64)[None,:]
    count,bad,worst,first=0,0,0,None
    for lo in range(0,HIGH+1,128):
        d=np.arange(lo,min(lo+128,HIGH+1),dtype=np.int32)[:,None]
        n,p=rows(d,x)
        if lo==0:assert np.array_equal(p[0],a) and np.array_equal(n[0],-a-1)
        whole=np.c_[n[:,::-1],p]
        assert whole.min()>=-31744 and whole.max()<31744
        hit=np.diff(whole,axis=1)<=0
        tally=hit.sum(1)
        count+=int(tally.sum())
        bad+=int((tally>0).sum())
        worst=max(worst,int(tally.max()))
        if hit.any() and first is None:
            j,k=map(int,np.argwhere(hit)[0])
            first=dict(shift_code=int(d[j,0]),indexes=[k,k+1],result=whole[j,k:k+2].tolist())
    return dict(bf16_cases=65536,alphabet=2*len(a),nonnegative_shifts=HIGH+1,
                pairs=int(2*len(a)*(HIGH+1)),bad_rows=bad,bad_adjacencies=count,worst=worst,
                first=first,accepted=bad==0)
if __name__=='__main__':print(json.dumps(run(),indent=2))
