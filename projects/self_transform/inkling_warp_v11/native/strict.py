"""Second candidate. Record a compact digest in shift-major, source-rank order."""
from alphabet import alphabet,rows,HIGH
import numpy as np,hashlib,json
def strict(d,x):
    n,p=rows(d,x)
    p[:,1:]=np.maximum(p[:,1:],p[:,:-1]+1)
    return np.c_[n[:,::-1],p]
def run():
    a=alphabet()
    x=a.astype(np.uint16).view(np.float16).astype(np.float64)[None,:]
    digest=hashlib.sha256()
    count=0
    for lo in range(0,HIGH+1,128):
        d=np.arange(lo,min(lo+128,HIGH+1),dtype=np.int32)[:,None]
        im=strict(d,x)
        if lo==0:assert np.array_equal(im[0],np.r_[-1-a[::-1],a])
        assert im.min()>=-31744 and im.max()<31744
        assert (np.diff(im,axis=1)>0).all()
        raw=np.where(im>=0,im,32767-im).astype('<u2')
        digest.update(memoryview(raw).cast('B'))
        count+=im.size
    return dict(accepted=True,bytes=digest.hexdigest(),nonnegative_pairs=count,
                total_with_negative_mirrors=count*2-2*len(a))
if __name__=='__main__':print(json.dumps(run(),indent=2))
