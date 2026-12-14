"""A single-writer reversible native merge. No output index survives outside the weights,
except in the explicit side stream control. Signs of zero count when comparing bytes.
"""
import ctypes as c,hashlib,os,time
import numpy as np
from choices import turn,need,Capacity

SCAN=c.CDLL(os.environ['CELLS_LIB']).inspect_cells
SCAN.argtypes=[c.c_int,c.c_void_p,c.c_void_p,c.c_int]+[c.c_void_p]*7
SCAN.restype=c.c_int
CHUNK=64
METHODS=('external','scalar','single','straight','pairs','phase')
def alphabet():
    indices=np.arange(65536,dtype='u4')<<16
    with np.errstate(over='ignore',invalid='ignore'):
        b=indices.view('f4').astype('f2')
    pos=np.unique(b[:32768][np.isfinite(b[:32768])].view('u2'))
    need(len(pos)==4352,'source alphabet')
    words=np.r_[pos[::-1]+32768,pos].astype('<u2')
    words.flags.writeable=False
    return words

ALPH=alphabet()
def sha(*x):
    h=hashlib.sha256()
    for v in x:h.update(v)
    return h.hexdigest()

def tiles(n):
    for i in range(0,n,CHUNK):yield slice(i,min(n,i+CHUNK))
def change(factors,sl):
    a,b=factors
    shift=np.zeros((sl.stop-sl.start,b.shape[1]),'f8')
    for k in range(b.shape[0]):
        shift+=np.multiply(a[sl,k,None],b[k,None,:],dtype='f8')
    need(np.isfinite(shift).all() and np.max(np.abs(shift))<=.25,'invalid displacement')
    return shift

def inspect(w,d,mode):
    need(mode in range(5) and w.dtype==np.uint16 and d.dtype==np.float64 and
         w.shape==d.shape and 0<w.size<=3072*96 and
         all(x.flags.c_contiguous and x.flags.aligned for x in (w,d)),'tile')
    y=np.empty_like(w)
    out=[y]
    if mode in (0,1,4):
        out.extend(np.empty_like(w) for _ in range(3))
        out.append(np.empty_like(w,dtype=np.uint8))
    if mode==4:out.extend(np.empty_like(w) for _ in range(2))
    bad=SCAN(w.size,w.ctypes.data,d.ctypes.data,mode,*(x.ctypes.data for x in out),*([None]*(7-len(out))))
    need(bad==0,'bad cell '+str(bad))
    return out

class Stream:
    """Little-endian concatenation of the minimum fixed length rank of each row."""
    def __init__(self,known=None):
        self.data=known if known is not None else bytearray()
        self.idx=0
        self.rev=known is not None
    def index(self,x,K):
        k=(K-1).bit_length()
        off,s=divmod(self.idx,8)
        self.idx+=k
        end=(self.idx+7)//8
        if self.rev:
            need(len(self.data)>=end,'truncated')
            code=(int.from_bytes(self.data[off:end],'little')>>s)&((1<<k)-1)
            need(code<K,'bad rank')
            return code
        need(0<=x<K,'invalid digit')
        raw=int.from_bytes(self.data[off:end],'little')|(x<<s)
        self.data[off:end]=raw.to_bytes(end-off,'little')
        return x
    def finish(self):
        need(len(self.data)==(self.idx+7)//8,'unused bytes')
        if self.idx%8:need(self.data[-1]>>(self.idx%8)==0,'padding')
        return bytes(self.data)

def rank(count,digit,indices):
    K=1
    r=0
    for i in indices:
        r+=K*int(digit[i])
        K*=int(count[i])
    return K,r

def tile(w,d,method,reverse,stream=None):
    if method=='scalar':return inspect(w,d,3 if reverse else 2)[0]
    y,first,m,digit,free=inspect(w,d,int(reverse))
    if reverse:
        lists=np.nonzero(w!=y)
        changed=[[] for _ in range(len(w))]
        for i,j in zip(*[v.tolist() for v in lists],strict=True):changed[i].append(j)
    for i in range(len(w)):
        indices=np.flatnonzero(m[i]>1).tolist()
        if not indices:
            if reverse:need(not changed[i],'spurious bit')
            continue
        K,x=rank(m[i],digit[i],indices)
        if method=='external':
            if reverse:need(not changed[i],'modified side-stream sum')
            x=stream.index(x,K)
        elif reverse:
            _,x=turn(y[i],free[i],K,changed[i],method)
        else:
            _,flips=turn(y[i],free[i],K,x,method)
            y[i,flips]^=1
        if reverse:
            for j in indices:
                x,k=divmod(x,int(m[i,j]))
                first[i,j]+=k
            need(not x,'unused class information')
    if reverse:return ALPH[first]
    return y

def move(w,factors,factor_sha,method,old,expected,reverse=False,side=None):
    """Exclusive uninterrupted writer. The expected hashes are a verification condition only."""
    tic=time.perf_counter()
    need(method in METHODS and type(reverse) is bool,'method')
    need((type(side) is bytes) if method=='external' and reverse else side is None,'unexpected side stream')
    need(w.ndim==2 and w.shape[0]>0 and 0<w.shape[1]<=3072 and w.dtype==np.uint16 and
         w.flags.writeable and w.flags.c_contiguous and w.flags.aligned,'words')
    a,b=factors
    need(a.ndim==b.ndim==2 and a.shape[1]==b.shape[0]>0 and
         (a.shape[0],b.shape[1])==w.shape and all(not v.flags.writeable and
         v.dtype in (np.float32,np.float64) and v.flags.c_contiguous and
         not np.shares_memory(v,w) for v in factors),'factors')
    need(sha(*factors)==factor_sha and sha(w)==old,'source pin')
    before=time.perf_counter()
    bits=None
    for commit in (False,True):
        h=hashlib.sha256()
        pipe=Stream(side) if method=='external' else None
        for sl in tiles(len(w)):
            live=tile(w[sl],change(factors,sl),method,reverse,pipe)
            if commit:w[sl]=live
            else:h.update(live)
            del live
        if method=='external':
            if commit:need(bits==pipe.finish(),'changed recovery data')
            else:bits=pipe.finish()
        if not commit:
            need(h.hexdigest()==expected,'preflight mismatch')
            ready=time.perf_counter()
    done=time.perf_counter()
    after=sha(w)
    need(after==expected and sha(*factors)==factor_sha,'write mismatch')
    return (bits if not reverse else None),dict(sha=after,side_bytes=0 if bits is None else len(bits),
           pin_s=before-tic,preflight_s=ready-before,commit_s=done-ready,verify_s=time.perf_counter()-done,
           elapsed_s=time.perf_counter()-tic)
