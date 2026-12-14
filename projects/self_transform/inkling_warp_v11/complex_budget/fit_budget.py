"""Finite scalar responses, bit allocation and fitting on a low-rank target."""
from dataclasses import dataclass
import numpy as np
from books import roster,table
import math

CAP=32
MAXR=28
# All coefficients, including phase, are selected before running the integer kernel.
ANGLES=(0,4,-4,8,-8,12,-12)
SWEEPS=5
RESPONSES=6

@dataclass
class Code:
    bits:int
    alphabet:int
    scale:float
    ids:np.ndarray

    def value(self):
        return table(self.bits,self.alphabet)[self.ids].astype(float).ravel()*self.scale

    def desc(self):
        return self.bits+8*self.alphabet

def rotate(x,angles):
    """x -> R(theta) x in adjacent column pairs, tan(theta/2)=angle/64."""
    x=x.reshape(-1,24,64,2)
    a=np.array(angles,dtype=np.float64)[:,None]/64.
    c,s=(1-a*a)/(1+a*a),2*a/(1+a*a)
    return np.stack((c*x[...,0]-s*x[...,1],s*x[...,0]+c*x[...,1]),-1).reshape(-1,3072)

def thresholds(tab):
    return (tab[1:,0]+tab[:-1,0])*.5

def nearest(x,tab,scale):
    # Minimise distances in the stored alphabet, including the vector norm term.
    if tab.shape[1]==1:
        return np.searchsorted(thresholds(tab),x/scale).astype('u1')
    y=(x.reshape(-1,tab.shape[1])/scale).astype('f')
    distance=y@tab.T
    distance-=.5*(tab*tab).sum(1)
    return distance.argmax(1).astype('u1')

def sse(x,y):
    d=x-y
    return float(d@d)

def response(x,bits,alphabet):
    tab=table(bits,alphabet)
    # Start at RMS, compute response in the actually stored half precision.
    scale=float(np.sqrt(x@x/len(x)))
    if not np.isfinite(scale) or scale>65504:raise ValueError('target scale')
    scale=max(scale,2.**-24)
    best=None
    prior=None
    for _ in range(RESPONSES):
        ids=nearest(x,tab,scale)
        y=tab[ids].ravel().astype(float)
        yy=y@y
        if not yy:break
        scale=float(np.float16(min(max((x@y)/yy,2.**-24),65504.)))
        e=sse(x,y*scale)
        if best is None or e<best[0]:
            best=(e,Code(bits,alphabet,scale,ids))
        if scale==prior:break
        prior=scale
    if best is None:raise ValueError('degenerate response')
    return best

def fit_vector(x,bits,method):
    return min((response(x,bits,f) for f in roster(method,bits)),key=lambda t:t[0])[1]

def choices(x):
    return {(b,a):response(x,b,a) for b in range(1,7) for a in roster('phase',b)}

def menu(z,method):
    return [min((z[b,a] for a in roster(method,b)),key=lambda t:t[0])[1] for b in range(1,7)]

def factors(codes):
    return np.column_stack([u.value() for u,v in codes]),np.stack([v.value() for u,v in codes])

def gain(x,y,u,v):
    return 2.*float(x@u)*float(y@v)-float(u@u)*float(v@v)

def allocate(gains,cap=CAP):
    # The per-component objective is a separable surrogate. Only the full score counts.
    scores={0:(0.,())}
    for row in gains:
        new={}
        for prev,(score,rates) in scores.items():
            for b,z in enumerate([0.,*row]):
                if prev+b<=cap and (prev+b not in new or score+z>new[prev+b][0]):
                    new[prev+b]=(score+z,rates+(b,))
        scores=new
    return max(scores.values(),key=lambda s:s[0])

def initial(u,v,options,method):
    terms=[]
    for a,b in options:
        terms.append(list(zip(menu(a,method),menu(b,method))))
    gain_mat=[[gain(u[:,i],v[i],a.value(),b.value()) for a,b in row] for i,row in enumerate(terms)]
    score,rates=allocate(gain_mat)
    return [(row[b-1]) for row,b in zip(terms,rates) if b],score,rates

def errsq(u,v,a,b):
    return float(((u.T@u)*(v@v.T)).sum()-2.*((a.T@u)*(b@v.T)).sum()+((a.T@a)*(b@b.T)).sum())

def best_angles(v,codes,a,b,u):
    """Choose each of 24 common phases using one fixed-code assignment pass."""
    best=np.full(24,np.inf)
    angles=np.zeros(24,dtype='i1')
    for r in ANGLES:
        val=rotate(b,np.full(24,r))
        guess=[]
        for y,(_,part) in zip(val,codes):
            tab=table(part.bits,part.alphabet)
            ids=nearest(y,tab,part.scale)
            guess.append(tab[ids].astype(float).ravel()*part.scale)
        val=rotate(np.stack(guess),np.full(24,-r))
        # Scores include interactions with all terms of the target.
        scores=((a.T@a@val-2.*(a.T@u@v))*val).reshape(-1,24,128).sum((0,2))
        angles[scores<best]=r
        best=np.minimum(scores,best)
    return angles

def refine(u,v,codes,method,angles):
    # All objective traces include cross-component effects. No estimator is sampled.
    u=np.ascontiguousarray(u,dtype=float)
    v=np.ascontiguousarray(rotate(v,angles),dtype=float)
    a,b=factors(codes)
    codes=codes.copy()
    trace=[errsq(u,v,a,b)]
    accepted=[]
    for _ in range(SWEEPS):
        count=0
        for i,(left,right) in enumerate(codes):
            z=b[i]
            minimizer=(u@(v@z)-a@(b@z))/(z@z)+a[:,i]
            cand=fit_vector(minimizer,left.bits,method)
            if sse(minimizer,cand.value())<sse(minimizer,a[:,i]):
                a[:,i]=cand.value()
                left=cand
                count+=1
            z=a[:,i]
            minimizer=((z@u)@v-(z@a)@b)/(z@z)+b[i]
            cand=fit_vector(minimizer,right.bits,method)
            if sse(minimizer,cand.value())<sse(minimizer,b[i]):
                b[i]=cand.value()
                right=cand
                count+=1
            codes[i]=(left,right)
        accepted.append(count)
        trace.append(errsq(u,v,a,b))
        if trace[-1]>trace[-2]+1.e-12*max(1.,trace[0]):raise ArithmeticError('loss rose')
    return codes,trace,accepted

def solve(u,v,options,method,turn):
    codes,score,rates=initial(u,v,options,method)
    zero=np.zeros(24,dtype='i1')
    if turn:
        a,_=factors(codes)
        # Start from retained unquantized right singular components for this intervention.
        b=v[[i for i,r in enumerate(rates) if r]]
        angles=best_angles(v,codes,a,b,u)
        if angles.any():
            codes=[(left,fit_vector(x,right.bits,method))
                   for (left,right),x in zip(codes,rotate(b,angles))]
    else:angles=zero
    result,trace,count=refine(u,v,codes,method,angles)
    return result,angles,dict(accepted=count,sse=trace,rates=list(rates),separable_gain=score)

def prepare(u,v):
    return [(choices(a),choices(b)) for a,b in list(zip(u.T,v))[:MAXR]]
