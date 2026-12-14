"""An additional finite option inside the original adaptive allocator."""
import numpy as np
import fit_budget as old
from path_dp import solve,restore,require
from pt_code import RATES

PATH=6
class ContextCode(old.Code):
    def __init__(self,bits,scale,ids,book):
        super().__init__(bits,PATH,scale,ids)
        self.book=book
    def value(self):
        return restore(self.ids,self.bits,self.book[self.bits]).ravel()*self.scale

def symbols(x,b,book,scale):
    return solve(x.reshape(1,-1,2),book[b],b,scale)[0][0]

def quantize(x,b,book):
    scale=max(float(np.sqrt(x@x/len(x))),2.**-24)
    require(np.isfinite(scale) and scale<=65504.,'factor not representable')
    best=None
    for _ in range(old.RESPONSES):
        ids=symbols(x,b,book,scale)
        y=restore(ids,b,book[b]).ravel()
        yy=y@y
        if not yy:break
        proposal=float(np.float16(min(max((x@y)/yy,2.**-24),65504.)))
        mse=old.sse(x,y*proposal)
        if best is None or mse<best[0]:best=mse,ContextCode(b,proposal,ids,book)
        if proposal==scale:break
        scale=proposal
    require(best is not None,'degenerate path')
    return best

def fit(x,b,book):
    # All earlier alternatives are still available. No ties favor the new edge type.
    z=old.fit_vector(x,b,'phase')
    if b in RATES:
        error,n=quantize(x,b,book)
        if error<old.sse(x,z.value()):return n
    return z

def choices(shared,x,book):
    z=old.menu(shared,'phase')
    for b in RATES:
        error,n=quantize(x,b,book)
        if error<old.sse(x,z[b-1].value()):z[b-1]=n
    return z

def start(u,v,shared,book):
    menu=[]
    for i,(a,b) in enumerate(shared):
        left=choices(a,u[:,i],book)
        right=choices(b,v[i],book)
        menu.append(list(zip(left,right,strict=True)))
    gains=[[old.gain(u[:,i],v[i],x.value(),y.value()) for x,y in row] for i,row in enumerate(menu)]
    score,rates=old.allocate(gains)
    return [row[r-1] for r,row in zip(rates,menu,strict=True) if r],score,rates

def turns(u,v,a,unrounded,codes,book):
    # A whole-vector sequence can cross head boundaries. A path under a
    # common trial angle suggests orientations. After choosing, refit the
    # ENTIRE path at the resulting mixed orientation. Only that fit counts.
    best=np.full(24,np.inf)
    angles=np.zeros(24,dtype='i1')
    for r in old.ANGLES:
        trial=old.rotate(unrounded,np.full(24,r))
        guess=[]
        for y,(_,part) in zip(trial,codes,strict=True):
            if part.alphabet!=PATH:
                tab=old.table(part.bits,part.alphabet)
                ids=old.nearest(y,tab,part.scale)
                guess.append(tab[ids].astype(float).ravel()*part.scale)
            else:
                ids=symbols(y,part.bits,book,part.scale)
                guess.append(restore(ids,part.bits,book[part.bits]).ravel()*part.scale)
        val=old.rotate(np.stack(guess),np.full(24,-r))
        scores=((a.T@a@val-2.*(a.T@u@v))*val).reshape(-1,24,128).sum((0,2))
        angles[scores<best]=r
        best=np.minimum(best,scores)
    return angles

def optimize(u,v,shared,book):
    codes,score,rates=start(u,v,shared,book)
    a,_=old.factors(codes)
    b=v[[i for i,r in enumerate(rates) if r]]
    angle=turns(u,v,a,b,codes,book)
    if angle.any():
        codes=[(left,fit(z,right.bits,book))
               for (left,right),z in zip(codes,old.rotate(b,angle),strict=True)]
    u=np.ascontiguousarray(u,dtype=float)
    v=np.ascontiguousarray(old.rotate(v,angle),dtype=float)
    a,b=old.factors(codes)
    trace=[old.errsq(u,v,a,b)]
    accepted=[]
    for _ in range(old.SWEEPS):
        count=0
        for i,(left,right) in enumerate(codes):
            z=b[i]
            exact=(u@(v@z)-a@(b@z))/(z@z)+a[:,i]
            cand=fit(exact,left.bits,book)
            if old.sse(exact,cand.value())<old.sse(exact,a[:,i]):
                a[:,i]=cand.value()
                left=cand
                count+=1
            z=a[:,i]
            exact=((z@u)@v-(z@a)@b)/(z@z)+b[i]
            cand=fit(exact,right.bits,book)
            if old.sse(exact,cand.value())<old.sse(exact,b[i]):
                b[i]=cand.value()
                right=cand
                count+=1
            codes[i]=(left,right)
        accepted.append(count)
        trace.append(old.errsq(u,v,a,b))
        require(trace[-1]<=trace[-2]+1.e-12*max(1.,trace[0]),'fit worsened')
    return codes,angle,dict(accepted=accepted,sse=trace,rates=list(rates),separable_gain=score)
