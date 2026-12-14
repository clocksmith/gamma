"""Half-precision planes and a transparent reversible projection schema."""
import ctypes as c
from functools import lru_cache
import hashlib,math,os,struct,zlib
import numpy as np
import native as core
from axes import require
from project import keys

MAGIC=b'IJ01'
FORMAT=struct.Struct('<4sBBBBII32s32s32s')
PILOT=8*FORMAT.size
assert PILOT==896
ARMS=('direct','binary16','phase16','binary64')
MODES={'binary16':(2,16),'phase16':(4,16),'binary64':(2,64)}
api=c.CDLL(os.environ['CELLS_LIB'])
api.cast_grid.argtypes=[c.c_void_p]
api.arrange.argtypes=[c.c_int,c.c_void_p,c.c_void_p]
api.origin.argtypes=[c.c_int,c.c_void_p,c.c_void_p,c.c_int]+[c.c_void_p]*4
api.solve.argtypes=[c.c_uint]*4+[c.c_void_p]*4+[c.c_int]
TAGS=tuple(keys())
GRAY=np.array([0,1,3,2],dtype='u1')
def digest(*items):
    d=hashlib.sha256()
    for a in items:d.update(a)
    return d.digest()

def bits(x):return np.unpackbits(np.frombuffer(x,'u1'),bitorder='little')
def packed(v):return np.packbits(v,bitorder='little').tobytes()
def plane(x):
    require(x.dtype==np.uint16 and x.size>0 and x.size<=196608 and
            x.flags.aligned and x.flags.c_contiguous,'half input')
def shape(site):
    require(isinstance(site,int) and 0<=site<120,'site')
    name=TAGS[site][1]
    if name.endswith('o_proj.linear.weight'):return (2304,3072)
    if name.endswith(('q_proj.linear.weight','o_proj.gate_proj.weight')):return (3072,2304)
    return (1024,2304)
def factor_size(s):return 64*sum(s)
def factor_data(ab):
    a,b=ab
    require(a.ndim==2 and b.ndim==2 and a.shape[0]==32==b.shape[1] and
            all(x.dtype==np.uint16 and x.flags.c_contiguous for x in ab),'factors')
    return a.tobytes()+b.tobytes()
def materialize(raw,s):
    n,m=s
    require(len(raw)==factor_size(s),'payload size')
    data=np.frombuffer(raw,'<u2')
    require(np.all((data&32640)!=32640),'nonfinite factors')
    w=(data.astype('<u4')<<16).view('<f4')
    return w[32*m:].reshape(n,32),w[:32*m].reshape(32,m)

def compress(raw):
    items=[raw,zlib.compress(raw,9),zlib.compress(raw[::2]+raw[1::2],9)]
    j=min(range(len(items)),key=lambda x:len(items[x]))
    return j,items[j],list(map(len,items))
def expand(compressed,idx,size):
    if idx==0:
        require(len(compressed)==size,'raw mode')
        return compressed
    require(idx in (1,2),'unknown codec')
    r=zlib.decompressobj()
    buf=r.decompress(compressed,size+1)
    require(len(buf)==size and r.eof and not r.unused_data and not r.unconsumed_tail,'deflate size')
    if idx==1:return buf
    return np.frombuffer(buf,'u1').reshape(2,-1).T.copy().tobytes()

def intervals(w,d,reverse):
    plane(w)
    require(w.shape==d.shape and d.dtype==np.float64 and d.flags.aligned and
            d.flags.c_contiguous and type(reverse) is bool,'displacements')
    out=[np.empty_like(w) for _ in range(4)]
    code=api.origin(w.size,w.ctypes.data,d.ctypes.data,int(reverse),*(a.ctypes.data for a in out))
    require(code==0,'origin '+str(code))
    return out

def rank(m,digits):
    a=m.ravel()
    b=digits.ravel()
    v=0;K=1
    for j in np.flatnonzero(a>1):
        require(int(b[j])<int(a[j]),'rank range')
        v+=K*int(b[j])
        K*=int(a[j])
    n=(K-1).bit_length()
    return n,v.to_bytes((n+7)//8,'little')
def unrank(first,m,n,b):
    require(len(b)==(n+7)//8,'rank bytes')
    v=int.from_bytes(b,'little')
    K=1
    a=m.ravel()
    f=first.ravel()
    for j in np.flatnonzero(a>1):
        v,d=divmod(v,int(a[j]))
        K*=int(a[j])
        f[j]+=d
    require(not v and (K-1).bit_length()==n,'invalid origin')
    return core.ALPH[first]

def order(row):
    plane(row)
    out=np.empty(row.size,'u4')
    n=api.arrange(row.size,row.ctypes.data,out.ctypes.data)
    require(n>PILOT and n<=len(out) and n%2==0,'capacity or exponent')
    return out[:PILOT],out[PILOT:n]

@lru_cache(maxsize=2)
def spread(n):
    k=(n-1).bit_length()
    x=np.arange(1<<k,dtype='<u4')
    y=np.zeros_like(x)
    for j in range(k):
        y=(y<<1)|((x>>j)&1)
    idx=y[y<n]
    idx.flags.writeable=False
    return idx

def positions(where):
    pairs=where.reshape(-1,2)
    return pairs[spread(len(pairs))].reshape(-1)

def spacing(w):
    return (np.maximum(1,(w&32767)>>10)-1).astype('u1')

def corners(v):
    q=((v&1)^(v>>15)).astype('u1')
    return GRAY[q[::2]+2*q[1::2]]

def from_corners(p,v):
    k=GRAY[p]
    a=np.empty(2*len(p),'u1')
    a[::2]=k&1
    a[1::2]=k>>1
    return a^(v>>15).astype('u1')

def solve(k,gen,ph,ex,d,write):
    g,t=MODES[k]
    require(all(x.dtype==np.uint8 and x.ndim==1 and x.flags.c_contiguous for x in (gen,ph,ex,d))
            and len(gen)==32 and len(ph)==len(ex) and 0<=len(d)<=len(ex)<=196608
            and type(write) is bool and (ph if write else d).flags.writeable,'path')
    code=api.solve(len(ph),len(d),g,t,*(x.ctypes.data for x in (gen,ph,ex,d)),int(write))
    require(code==0,'path failure '+str(code))

def payload(w,where,arm,config,length,body=None):
    """This primitive represents the IJ01 numerical fragment and origin digits of one strip."""
    write=body is not None
    require(arm in ARMS and length>=0 and length*8<=len(where) and
            (not write or (type(body) is bytes and len(body)==length)),'strip capacity')
    a=w.ravel()
    if not length:return None if write else b''
    if arm=='direct':
        p=where[:8*length]
        if not write:return packed(a[p]&1)
        a[p]=(a[p]&65534)|bits(body)
        return None
    col=positions(where)
    v=a[col]
    e=spacing(v)
    if write:msg=bits(body)
    else:msg=np.zeros(length*8,'u1')
    if arm=='phase16':
        require(np.array_equal(e[::2],e[1::2]),'non-square')
        ph=corners(v)
        ex=e[::2].copy()
        digit=msg[::2]+2*msg[1::2]
    else:
        ph=(v&1).astype('u1')
        ex=e
        digit=msg
    solve(arm,config[arm],ph,ex,digit,write)
    if write:
        a[col]=(v&65534)|(from_corners(ph,v) if arm=='phase16' else ph)
        return None
    if arm=='phase16':
        msg[::2]=digit&1
        msg[1::2]=digit>>1
    return packed(msg)

def fragment(t,L,T):return slice(t*L//T,(t+1)*L//T)

def insert(q,normal,site,t,T,arm,codec,compressed,fhash,n,side,config):
    pilot,where=order(normal)
    body=compressed[fragment(t,len(compressed),T)]+side
    payload(normal,where,arm,config,len(body),body)
    h=FORMAT.pack(MAGIC,site,ARMS.index(arm),t,codec,len(compressed),n,fhash,digest(q),bytes(32))[:-32]
    x=normal.ravel()
    x[pilot]&=65534
    h+=digest(h,x)
    x[pilot]|=bits(h)
    return normal,len(where)

def extract(w,site,t,T,config,size):
    pilot,where=order(w)
    x=w.ravel()
    h=packed(x[pilot]&1)
    magic,s,k,i,codec,L,n,fhash,start,check=FORMAT.unpack(h)
    require(magic==MAGIC and s==site and k<len(ARMS) and i==t and codec<=2 and
            0<L<=size and 0<=n<=len(where),'frame')
    # Never touch the writer's words during verification.
    v=x.copy()
    v[pilot]&=65534
    require(digest(h[:-32],v)==check,'stripe integrity')
    part=fragment(t,L,T)
    length=part.stop-part.start
    body=payload(w,where,ARMS[k],config,length+(n+7)//8)
    return (ARMS[k],codec,L,fhash),body[:length],(start,n,body[length:])
