"""Integer realizations. A small tile is temporary. No clean copy is retained."""
import hashlib,time
from fractions import Fraction
import numpy as np
import torch as t
import qr
from turn_guard import need

def exact(a,b,scale):
    return round(sum((Fraction(float(x))*Fraction(float(y)) for x,y in zip(a,b,strict=True)),
                     Fraction(0))/Fraction(float(scale)))

def delta(a,b,scale):
    # Input FP32, so each finite product is exactly representable in FP64.
    # The error is bounded by gamma_4 times the absolute product sum
    # (three reductions and division). Expand by 8x and include rounding
    # of the error test itself. No subnormal FP64 arithmetic is needed.
    need(a.dtype==b.dtype==scale.dtype==np.float64 and a.shape[0]==b.shape[1]==4,'rank')
    n=len(b)
    need(n==len(scale) and np.min(scale)>0,'scale')
    dot=b@a
    by_hand=np.zeros_like(dot)
    mag=np.zeros_like(dot)
    for j in range(4):
        term=b[:,j,None]*a[None,j,:]
        by_hand+=term
        mag+=abs(term)
    z=dot/scale[:,None]
    other=by_hand/scale[:,None]
    need(np.isfinite(z).all() and np.max(abs(z))<=1e8,'invalid step')
    eps=32*np.finfo(np.float64).eps*(1+mag/scale[:,None])
    need(np.all(abs(z-other)<=eps),'independent component product')
    step=np.rint(z)
    ambiguous=abs(abs(z-step)-.5)<=eps
    need(np.all((step==np.rint(other))|ambiguous),'roundoff away from boundary')
    for i,j in zip(*np.nonzero(ambiguous)):
        step[i,j]=exact(a[:,j],b[i],scale[i])
    return step.astype(np.int32),int(ambiguous.sum())

@t.no_grad()
def apply(live,blob,undo=False):
    tick=time.monotonic()
    with live.lock:
        need(len(blob)==4*4*(qr.WIDTH+qr.OUTPUT),'size')
        identity=qr.sha(blob)
        need(live.current==(identity if undo else None),'wrong merge order')
        expected=live.last if undo else (live.base,live.compute)
        need(live.hashes()==expected and live.m.layers[23][qr.SITE] is live.view and
             live.m.d['model.layers.23.'+qr.SITE] is live.view,'corrupt input')
        param=np.frombuffer(blob,dtype='<f4').astype(np.float64)
        need(np.isfinite(param).all(),'factor')
        edge=4*qr.WIDTH
        a=param[:edge].reshape(4,qr.WIDTH)
        b=param[edge:].reshape(qr.OUTPUT,4)
        decoded=time.monotonic()
        start=None
        for write in (False,True):
            digest=hashlib.sha256()
            low=high=tie=changes=0
            for i,j in qr.tiles():
                scale=live.scale[i:j].numpy().reshape(-1).astype(np.float64).repeat(2)
                diff,num=delta(a,b[2*i:2*j],scale)
                digest.update(memoryview(diff).cast('B'))
                tie+=num
                changes+=int(np.count_nonzero(diff))
                old=live.q[i:j].view(-1,qr.WIDTH)
                result=old.numpy().astype(np.int32)+(-diff if undo else diff)
                low=min(low,int(result.min()))
                high=max(high,int(result.max()))
                need(-32768<=low and high<=32767,'preflight overflow')
                if write:
                    old.copy_(t.from_numpy(result))
                    live.view[2*i:2*j].copy_((live.q[i:j].float()*live.scale[i:j]).flatten(0,1))
            field=digest.hexdigest()
            if not write:
                trial=field
                start=time.monotonic()
            else:
                need(field==trial,'preflight field')
                written=time.monotonic()
        live.last=live.hashes()
        if undo:
            need(live.last==(live.base,live.compute),'inverse')
        live.current=None if undo else identity
        return dict(start=expected,stop=live.last,undo=undo,sha=identity,field=field,
                    elements=qr.OUTPUT*qr.WIDTH,changed=changes,exact=tie,low=low,high=high,
                    precheck_s=decoded-tick,preflight_s=start-decoded,write_s=written-start,
                    verify_s=time.monotonic()-written,expanded_factor_bytes=param.nbytes,
                    tile_shape=[2*qr.TILE,qr.WIDTH])
