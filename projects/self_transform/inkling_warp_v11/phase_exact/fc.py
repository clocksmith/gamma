"""Find witnesses by pruned finite search and install/undo them on an accepted Q16 state."""
import ctypes as ct
from functools import lru_cache
import hashlib,os,struct,sys,time
import numpy as np

M=1<<14
MAGIC=b'FC01'
DESC=struct.Struct('<4sBBHH22s')
def require(value,message):
    if not value:raise ValueError(message)
def sha(*items):
    h=hashlib.sha256()
    for x in items:h.update(x)
    return h.hexdigest()
@lru_cache(None)
def lib():
    m=ct.CDLL(os.environ['FINITE_LIB'])
    m.solve_cells.argtypes=[ct.c_int,ct.c_int]+[ct.c_void_p]*7
    m.solve_cells.restype=ct.c_int
    m.execute.argtypes=[ct.c_int]+[ct.c_void_p]*3+[ct.c_int]*3
    m.execute.restype=ct.c_int
    return m

def good(q):
    require(sys.byteorder=='little' and q.ndim==2 and q.dtype==np.int16 and q.flags.c_contiguous and q.flags.aligned
            and 0<q.shape[0]<=2304 and 0<q.shape[1]<=3072 and q.shape[1]%4==0,'grid')
def exact(q,w):
    good(q)
    good(w)
    require(q.shape==w.shape,'target')
    plain=np.empty(q.size//2,dtype='<i2')
    broad=np.empty_like(plain)
    codes=np.empty(q.size//4,dtype='u1')
    errors=np.empty((len(q),2),dtype=np.int64)
    counts=np.empty(2,dtype=np.uint64)
    rc=lib().solve_cells(*q.shape,*(z.ctypes.data for z in (q,w,plain,broad,codes,errors,counts)))
    require(rc==0 and (errors>=0).all() and (errors[:,1]<=errors[:,0]).all(),'optimizer failure')
    return plain,broad,codes,errors,counts

def make(root,q,words,codes=None):
    good(q)
    require(words.shape==(q.size//2,) and words.dtype==np.int16 and words.flags.c_contiguous
            and words.min()>=-M and words.max()<=M,'parameter')
    wide=codes is not None
    if wide:require(codes.dtype==np.uint8 and codes.shape==(q.size//4,) and codes.flags.c_contiguous,'quarters')
    pin=bytes.fromhex(root)
    require(len(pin)==32,'root')
    bits=DESC.pack(MAGIC,1,int(wide),*q.shape,pin[:22])+words.tobytes()
    if wide:bits+=codes.tobytes()
    return bits+bytes.fromhex(sha(b'FC01/1',pin,bits))
def decode(packet,root,q):
    good(q)
    pin=bytes.fromhex(root)
    require(type(packet) is bytes and len(pin)==32 and len(packet)>=64,'packet')
    wide=packet[5]
    require(wide in (0,1) and len(packet)==64+q.size+wide*q.size//4,'packet length')
    require(packet[:32]==DESC.pack(MAGIC,1,wide,*q.shape,pin[:22]),'header')
    require(packet[-32:]==bytes.fromhex(sha(b'FC01/1',pin,memoryview(packet)[:-32])),'checksum')
    j=np.frombuffer(packet,dtype='<i2',count=q.size//2,offset=32)
    require(j.flags.aligned and j.min()>=-M and j.max()<=M,'word')
    r=np.frombuffer(packet,dtype='u1',count=q.size//4,offset=32+q.size) if wide else None
    return j,r

def execute(q,s,root,present,packet,direction):
    start=time.perf_counter()
    good(q)
    require(s.shape==(len(q),1) and s.dtype==np.float32 and s.flags.c_contiguous
         and not np.shares_memory(q,s) and q.flags.writeable and np.isfinite(s).all() and s.min()>0,'scale')
    require(direction in (1,-1) and (direction==-1 or root==present) and sha(q,s)==present,'prior')
    a,r=decode(packet,root,q)
    before=time.perf_counter()
    for flag in (0,1):
        rc=lib().execute(q.size//2,q.ctypes.data,a.ctypes.data,None if r is None else r.ctypes.data,
                     int(r is not None),direction,flag)
        require(rc==0,'overflow or bad word')
        if not flag:middle=time.perf_counter()
    end=time.perf_counter()
    after=sha(q,s)
    require(direction==1 or after==root,'wrong return')
    done=time.perf_counter()
    return dict(after=after,elapsed_s=done-start,prepare_s=before-start,preflight_s=middle-before,
                commit_s=end-middle,check_s=done-end)
