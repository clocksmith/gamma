"""Integer summaries for a real factor product T = B A and a fixed sensed input X.

The products use signed radix 2**19 digits. Each dot of two digits has at
most 3072 terms, for an absolute sum below 2**50. All such products and
partial sums are exact in binary64, including any reordering in BLAS.
Accumulation of different powers uses Python integers.
"""
import math
import numpy as np

def require(condition,message):
    if not condition:raise ValueError(message)
def integral(a):
    # ndarrays of Python integers. Keep the conversion through signed 64 bits exact.
    if abs(a).max()<2.**62:return a.astype(np.int64).astype(object)
    return np.frompyfunc(int,1,1)(a)
def units(x):
    x=np.asarray(x,dtype=np.float64)
    require(np.isfinite(x).all() and np.array_equal(x,x.astype(np.float32).astype(float)),
            'not finite binary32 input')
    tiny=np.min(np.abs(x),where=x!=0,initial=1.)
    shift=max(0,24-math.frexp(float(tiny))[1])
    words=np.ldexp(x,shift)
    require((np.trunc(words)==words).all(),'fractional word')
    return words,shift
def digits(a):
    out=[]
    shift=0
    while a.any():
        part=np.fmod(a,524288.)
        if part.any():out.append((shift,part))
        a=(a-part)/524288.
        shift+=19
    return out
def exact_product(x,y):
    """x @ y.T, with both inputs integral, even when larger than 2**53."""
    require(x.ndim==y.ndim==2 and x.shape[1]==y.shape[1]<=3072,'product shape')
    require(x.dtype==y.dtype==np.float64,'digit dtype')
    require(all(np.isfinite(a).all() and (a==np.trunc(a)).all() for a in (x,y)),'fraction')
    left,right=digits(x),digits(y)
    total=np.zeros((len(x),len(y)),dtype=object)
    for sx,a in left:
        for sy,b in right:
            z=a@b.T
            require(abs(z).max()<2.**50,'digit dot overflow')
            total+=integral(z)*(1<<(sx+sy))
    return total

def trace_product(a,b):
    return int((a*b.T).sum())

class Summary:
    def __init__(self,a,b,gain,x,s):
        # A and B are the public factors. X contains all visited prompt ends.
        require(float(gain)==int(gain) and gain>0,'integral public scaling required')
        a,ka=units(a)
        b,kb=units(b)
        x,kx=units(x)
        s,ks=units(s)
        require(x.shape[1]==a.shape[1] and b.shape[1]==len(a) and
                s.shape==(len(b),1) and (s>0).all(),'target shape')
        self.columns=a.shape[1]
        self.k=max(ka+kb,ks)
        self.l=self.k+kx
        self.s=integral(s)*(1<<(self.k-ks))
        self.b=integral(b)*(int(gain)<<(self.k-ka-kb))
        # Small exact Gram matrices. Never materialize T.
        self.g=self.b.T@self.b
        self.w=exact_product(a,a)
        ax=exact_product(a,x)
        self.r=ax@ax.T
        self.y=self.b@ax
        self.w2=trace_product(self.g,self.w)
        self.r2=trace_product(self.g,self.r)
        require(self.r2==int((self.y**2).sum()),'trace')
        self.bounds=(int((self.s**2).sum())*self.columns,
                     int((self.s**2).sum())*int((abs(integral(x)).sum(1)**2).sum()))
        self.join=np.vstack((a,x))
        self.terms=len(a)

    def measure(self,tiles):
        """Input tiles contain D in integer row units. Return both exact squared errors."""
        pos=0
        w=self.w2
        r=0
        for q in tiles:
            require(q.ndim==2 and q.shape[1]==self.columns and len(q)>0 and
                    q.dtype.kind=='i' and -65535<=q.min()<=q.max()<=65535,'invalid delta')
            stop=pos+len(q)
            require(stop<=len(self.s),'height')
            u=self.s[pos:stop]
            norm=np.square(q.astype(np.int64)).sum(1,keepdims=True)
            w+=int(((u**2)*norm.astype(object)).sum())
            z=exact_product(q.astype(float),self.join)*u
            w-=2*int((z[:,:self.terms]*self.b[pos:stop]).sum())
            r+=int(np.square(z[:,self.terms:]-self.y[pos:stop]).sum())
            pos=stop
        require(pos==len(self.s) and w>=0 and r>=0,'incomplete displacement')
        return [w,r]

    def report(self):
        return dict(left=self.g.tolist(),weight=self.w.tolist(),response=self.r.tolist(),
                    norms=[self.w2,self.r2],bits=[2*self.k,2*self.l],four_bounds=list(self.bounds))
