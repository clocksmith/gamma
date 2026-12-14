"""Exact quarter turns and comparison representations in native rank coordinates."""
from math import factorial
import numpy as np

def require(ok,why):
    if not ok:raise ValueError(why)

def capacity(method,r):
    return {'turn':factorial(r)*(1<<(r-1)), 'perm':factorial(r),
            'dyadic':32**r,'external':1}[method]

def validate(f):
    a,b=f
    require(a.ndim==b.ndim==2 and a.shape[0]==b.shape[1]>1 and a.shape[1]>0 and b.shape[0]>0
       and all(x.dtype==np.uint16 and x.flags.c_contiguous and x.flags.writeable
           and np.all((x&0x7f80)!=0x7f80) for x in f)
       and not np.shares_memory(a,b),'rank shape or format')

def orient(f):
    """Read the signed permutation of the canonically oriented BF16 rows."""
    a,b=f
    signs=(a[:,0]>>15).tolist()
    data=[(v^(s<<15)).tobytes() for v,s in zip(a,signs,strict=True)]
    require(len(set(data))==len(a),'repeated rank axis')
    lookup={k:i for i,k in enumerate(sorted(data))}
    return [lookup[k] for k in data],signs

def index(perm,bits,proper):
    left=list(range(len(perm)))
    parity=n=0
    for k in perm:
        j=left.index(k)
        n=n*len(left)+j
        parity^=j&1
        left.pop(j)
    if proper:
        require(parity==sum(bits)%2,'reflection')
        n=(n<<(len(perm)-1))+sum(x<<i for i,x in enumerate(bits[:-1]))
    else:require(not any(bits),'sign in plain permutation')
    return n

def unpack(n,r,proper):
    zeros=[0]*r
    bits=[(n>>i)&1 for i in range(r-1)]+[0] if proper else zeros
    if proper:n>>=r-1
    left=list(range(r))
    perm=[]
    parity=0
    for j in reversed(range(r)):
        k,n=divmod(n,factorial(j))
        require(0<=k<=j,'permutation')
        parity^=k&1
        perm.append(left.pop(k))
    if proper:bits[-1]=parity^(sum(bits)%2)
    return perm,bits

def change_sign(f,i):
    a,b=f
    a[i]^=32768
    b[:,i]^=32768

def motion(f,i,j,rotation=True,reverse=False):
    """(u,v) -> (-v,u) on each side, swap alone for unsigned control."""
    require(i!=j,'two axes')
    a,b=f
    for view in (a,b.T):
        t=view[i].copy()
        view[i]=view[j]
        view[j]=t
    if rotation:change_sign(f,j if reverse else i)

def compile_rank(f):
    """One-time compilation. The publisher's earlier layout is not an undo target."""
    validate(f)
    p,s=orient(f)
    for i,v in enumerate(s):
        if v:change_sign(f,i)
    for i in range(len(p)):
        j=p.index(i)
        if i!=j:
            motion(f,i,j,False)
            p[i],p[j]=p[j],p[i]
    require(index(*orient(f),True)==0,'canonical')

def operations(perm,bits,rotation):
    out=[]
    p=list(range(len(perm)))
    s=[0]*len(p)
    for i,target in enumerate(perm):
        j=p.index(target)
        if i!=j:
            out.append((i,j))
            p[i],p[j]=p[j],p[i]
            s[i],s[j]=s[j]^int(rotation),s[i]
    need=[i for i in range(len(p)) if s[i]!=bits[i]]
    require(not need or (rotation and len(need)%2==0),'not proper')
    for i in range(0,len(need),2):out.extend([(need[i],need[i+1])]*2)
    return out

def extrema(x):
    fields=((x&32767)>>7).astype('i4')
    require(not np.any((fields==0)&((x&127)!=0)),'nonzero subnormal')
    hi=fields.max(1)
    fields[fields==0]=255
    lo=fields.min(1)
    require(np.all((hi>=1)&(hi<=254)),'zero or nonfinite component')
    return lo,hi

def centers(f):
    a,b=f
    la,ha=extrema(a)
    lb,hb=extrema(b.T)
    lo=np.maximum(1-la,hb-254)
    hi=np.minimum(254-ha,lb-1)
    m=(lo+hi)//2
    require(np.all((m-16>=lo)&(m+15<=hi)),'insufficient exponent range')
    return m

def scale(f,v):
    a,b=f
    for view,s in ((a,v),(b.T,-v)):
        E=(view&32767)>>7
        new=E+s[:,None]
        z=E==0
        require(np.all(z|((new>0)&(new<=254))),'range')
        view[:]=(view&0x807f)|(np.where(z,0,new).astype('u2')<<7)

def read_code(f,k):
    if k=='external':return 0
    if k=='dyadic':
        axes=-centers(f)
        require(np.all((-16<=axes)&(axes<=15)),'corrupt scale code')
        return sum((int(x)%32)<<(5*i) for i,x in enumerate(axes))
    return index(*orient(f),k=='turn')

def set_code(f,k,n,undo=False):
    r=len(f[0])
    require(0<=n<capacity(k,r),'digit')
    if k=='external':return 0
    if k=='dyadic':
        v=np.array([(((n>>(5*i))+16)%32)-16 for i in range(r)],dtype='i4')
        scale(f,-v if undo else v)
        return int(np.count_nonzero(v))
    moves=operations(*unpack(n,r,k=='turn'),k=='turn')
    for i,j in (reversed(moves) if undo else moves):motion(f,i,j,k=='turn',undo)
    return len(moves)

def decoded(f):
    a,b=f
    return tuple((x.astype('<u4')<<16).view('<f4') for x in (b,a))
