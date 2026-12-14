"""Integer target products, dry-run tiles and exact observer for the live row test."""
import ctypes as ct, hashlib, math, os, time
from collections import Counter
import numpy as np

W=3072
T=512
F=1<<20
TILE=32
P=ct.c_void_p
I=ct.c_int
dll=ct.CDLL(os.environ['TURN_LIB'])
dll.turn.argtypes=[I,I,P,P,P,P,P]
dll.turn.restype=I
dll.certify.argtypes=[I,P,P,P,P]
dll.certify.restype=I
dll.phase_workspace.argtypes=[]
dll.phase_workspace.restype=ct.c_size_t
WORK=dll.phase_workspace()
NAMES=('add','nearest','repaired','turn','inverse','signed')
def require(b,reason):
    if not b:raise ValueError(reason)

def sha(*arrays):
    h=hashlib.sha256()
    for a in arrays:h.update(a)
    return h.hexdigest()

def slices(n):
    for i in range(0,n,TILE):yield slice(i,i+TILE)

def correct(q,d):
    require(q.ndim==2 and q.shape[1]==W and 0<len(q)<=128 and q.dtype==np.int16 and
        d.dtype==np.int64 and d.shape==q.shape and q.flags.c_contiguous and d.flags.c_contiguous,'arrays')
    require(d.min()>=-65536*F and d.max()<=65536*F,'range')

def move(q,d,s,mode):
    correct(q,d)
    require(mode in range(5) and s.flags.c_contiguous and s.shape==(len(q),1) and s.dtype==np.float32,'mode or scales')
    out=np.zeros_like(q)
    z=np.zeros((len(q),3),np.int32)
    require(dll.turn(len(q),mode,q.ctypes.data,d.ctypes.data,s.ctypes.data,out.ctypes.data,z.ctypes.data)==0,'native call')
    return out,z

def costs(q,d,y):
    correct(q,d)
    require(y.shape==q.shape and y.flags.c_contiguous and y.dtype==np.int16,'observed codes')
    t=np.zeros((len(q),12),np.uint64)
    require(dll.certify(len(q),q.ctypes.data,d.ctypes.data,y.ctypes.data,t.ctypes.data)==0,'exact certificate')
    return t

def signed(q,d):
    # Start from the identity. Choose the sign of each diagonal and test
    # the signed adjacent swap by comparing integer inner products.
    x=q.astype(np.int64).reshape(len(q),-1,2)
    v=x*F+d.reshape(x.shape)
    permute=((np.abs(x[:,:,1])-np.abs(x[:,:,0]))*(np.abs(v[:,:,0])-np.abs(v[:,:,1]))>0)
    chosen=np.where(permute[:,:,None],x[:,:,::-1],x)
    sign=np.where(chosen*v<0,-1,1)
    out=(chosen*sign).reshape(q.shape).astype(np.int16)
    return np.ascontiguousarray(out),np.packbits(np.concatenate(
        (permute,sign[:,:,0]<0,sign[:,:,1]<0),axis=1),axis=1,bitorder='little')

def undo_signed(y,raw):
    p,s0,s1=np.split(np.unpackbits(raw,axis=1,bitorder='little'),3,axis=1)
    v=y.reshape(len(y),-1,2)*np.where(np.stack((s0,s1),axis=2),-1,1)
    return np.where(p[:,:,None],v[:,:,::-1],v).reshape(y.shape).astype(np.int16)

def nearest_high(x,s):
    # Independent bins via exponent and significand, no reinterpretation.
    a=np.minimum(16384.,np.maximum(256.,np.abs(x)))
    e=np.frexp(a*s)[1]-8
    step=np.ldexp(1.,e)
    z=np.floor(a*s/step)
    best=np.full_like(x,1.e7)
    found=np.zeros_like(x,dtype=np.int16)
    for offset in (-2,-1,0,1,2):
        k=z+offset
        mid=np.where(k<128,(128+k)*.5,np.where(k>=256,k+(k-256),k))
        # Scaled origin uses binary32 division then binary32 addition.
        raw=(np.sign(x)*mid*step).astype(np.float32)
        q=np.floor(raw/s+np.float32(.5))
        err=np.abs(q-x)
        replace=(np.abs(q)<=16384)&(err<best)
        best[replace]=err[replace]
        found[replace]=q[replace].astype(np.int16)
    return found

def observer_inverse(y,d,s):
    # Independent interval bisection for the inverse scale. Partition only
    # by edited codes and the product, with no access to the original row.
    small=y-((d+F//2)//F)
    active=np.abs(small)>T
    w=np.where(active,y-d/F,small.astype(np.float64))
    m=np.abs(w)
    high=np.where(active,w*w,0.)
    r=np.sum(y.astype(np.int64)**2-np.where(active,0,small)**2,axis=1,keepdims=True)
    lo,hi=np.full((len(d),1),-.45),np.full((len(d),1),4.)
    for _ in range(32):
        a=(lo+hi)/2
        y1=(m+2*T*a)/(1+2*a)
        h=np.where(active & (m<2*T*(1+a)),y1*y1,high/(1+a)**2)
        left=h.sum(1,keepdims=True)>r
        lo=np.where(left,a,lo)
        hi=np.where(left,hi,a)
    a=(lo+hi)/2
    t=np.where(m>=2*T*(1+a),m/(1+a),(m+2*T*a)/(1+2*a))
    return np.where(active,nearest_high(np.copysign(t,w),s),small).astype(np.int16)

def sorted_signs(q,d):
    t=q.astype(np.int64)*F+d
    perm=np.argsort(np.abs(t),axis=1,kind='stable')
    x=np.empty_like(q)
    np.put_along_axis(x,perm,np.sort(np.abs(q),axis=1),axis=1)
    return np.where(t<0,-x,x).astype(np.int16)

def freeze(rows):
    for a,b in rows:
        a.flags.writeable=b.flags.writeable=False
    return tuple(rows)

def validate(s,rows):
    require(s.ndim==2 and s.shape[1]==1 and s.dtype==np.float32 and
        np.isfinite(s).all() and np.min(s)>1.e-28 and np.max(s)<1.e16,'step size')
    require(len(rows)<=3,'aggregate')
    ceiling=0.
    for a,b in rows:
        r=a.shape[1]
        require(0<r<=64 and a.shape==(len(s),r) and b.shape==(r,W),'rank or site')
        for x in (a,b):
            require(x.dtype==np.float64 and not x.flags.writeable and x.flags.c_contiguous and
              np.isfinite(x).all() and np.all((x==0)|(np.abs(x)>1e-60)),'factors')
        ceiling+=float(np.max(np.abs(a)))*float(np.max(np.abs(b)))*r/float(np.min(s))
    # Round upward with slack and retain the exact test.
    ceiling=math.ceil(ceiling*1.00000000001)
    require(512*ceiling*F*2<1<<53,'product envelope')
    return ceiling

def product(s,rows,sl):
    if not rows:return None
    a,b=rows[0]
    z=a[sl]@b
    for a,b in rows[1:]:z+=a[sl]@b
    z/=s[sl]
    require(np.isfinite(z).all() and np.max(np.abs(z))<=65536,'factor product')
    return np.ascontiguousarray(np.rint(z*F),dtype=np.int64)

def transition(q,s,old,new,before,want=None):
    """Reads only verified active factors. Preflight all rows, then commit.

    No write access to any operand is allowed between passes except this
    routine's commit. Reject failed preflight without modifying even one code.
    """
    tic=time.perf_counter()
    require(q.ndim==2 and q.shape==(len(s),W) and q.dtype==np.int16 and
        q.flags.c_contiguous and q.flags.writeable and not s.flags.writeable,'resident')
    validate(s,old);validate(s,new)
    require(sha(q,s)==before,'wrong live source')
    ready=time.perf_counter()
    timings={'reconstruct_s':0.,'recover_s':0.,'solve_s':0.,'copy_s':0.}
    def tick(t,op):
        now=time.perf_counter()
        timings[op+'_s']+=now-t
        return now
    def step(sl,commit):
        src=q[sl];r=s[sl]
        start=time.perf_counter()
        a=product(s,old,sl);b=product(s,new,sl)
        t=tick(start,'reconstruct')
        base=src
        if old:
            base,proof=move(src,a,r,4)
            require(not proof[:,0].any(),'source inverse')
        t=tick(t,'recover')
        out=base
        if new:
            out,proof=move(base,b,r,3)
            require(not proof[:,0].any(),'destination rejection')
        t=tick(t,'solve')
        if commit:src[:]=out
        tick(t,'copy')
        return out
    h=hashlib.sha256()
    for sl in slices(len(s)):h.update(step(sl,False))
    h.update(s)
    prediction=h.hexdigest()
    require(want is None or want==prediction,'unexpected preflight destination')
    mid=time.perf_counter()
    for sl in slices(len(s)):step(sl,True)
    done=time.perf_counter()
    require(sha(q,s)==prediction,'incorrect commit')
    end=time.perf_counter()
    return dict(before=before,after=prediction,expected=want,seconds=end-tic,
                validation_s=ready-tic,preflight_s=mid-ready,write_s=done-mid,
                verification_s=end-done,**timings)
