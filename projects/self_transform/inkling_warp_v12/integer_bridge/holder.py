"""Single CPU owner. Read one BF16 array, keep the factors immutable, poison on failure."""
from __future__ import annotations
import ctypes as c
import os,sys,json,hashlib
from pathlib import Path
import numpy as np
import live,owner

need=live.require
tick=live.tick
SITES=owner.SITES
ALL=owner.ALL
HERE=Path(__file__).resolve().parent
TAGS=('plain','side','inside')
LEAVES=216
RAW=-1


def load(path):
    return json.loads(Path(path).read_bytes())


def digest(w):
    return hashlib.sha256(memoryview(w).cast('B')).digest()


def read(src=sys.stdin.buffer):
    need(sys.byteorder=='little','byte order')
    w=np.empty(owner.WORDS,'<u2')
    need(src.readinto(w)==w.nbytes and not src.read(1),'source stream')
    return w


def native():
    lib=c.PyDLL(os.environ['GRID_LIB'])
    def arr(t,shape,write=False):
        return np.ctypeslib.ndpointer(dtype=t,shape=shape,
              flags='C_CONTIGUOUS,ALIGNED'+(',WRITEABLE' if write else ''))
    w=arr('<u2',owner.WORDS,True)
    f=arr('<f4',(4,3,21504))
    exp=arr('i1',(3,2304))
    i=c.c_int
    for name in ['team','width_fast','bridge_preflight','bridge_work']:
        fun=getattr(lib,name)
        fun.argtypes=[]
        fun.restype=c.c_size_t if name.startswith('bridge_') else i
    lib.bridge_check.argtypes=[w,f,i,arr('i1',(3,2304),True),
                                arr('<u4',(LEAVES,3),True),arr('<i4',(LEAVES,2),True)]
    lib.bridge_check.restype=i
    lib.bridge_change.argtypes=[w,f,i,i,i,exp,c.c_void_p,c.c_void_p,c.c_uint32,
                                arr('u1',(3,72,32),True),arr('u1',(4,32),True)]
    lib.bridge_change.restype=i
    return lib


def bounds(lib,w,f,mode):
    exp=np.empty((3,2304),'i1')
    book=np.empty((LEAVES,3),'<u4')
    limits=np.empty((LEAVES,2),'<i4')
    ret=lib.bridge_check(w,f,mode,exp,book,limits)
    return ret,exp,book,limits


def compare(exp,book,limits,mode,sites):
    for i,name in enumerate(SITES):
        r=sites[name]
        b=book[i*72:(i+1)*72].copy()
        need(digest(exp[i]).hex()==r['shifts'],'exponents')
        need((b[:,0]>=b[:,1]).all() and (b[:,1]<=32768).all(),'block capacity')
        b[:,0]-=b[:,1]
        need(int(b[:,0].min())==r['min_margin'] and int(b[:,1].sum())==r['index_bits'],'block ledger')
        if mode==2:need(digest(b).hex()==r['block_ledger'],'carrier ordering')
        else:need(not b[:,2].any(),'plain mode')
        lo,hi=limits[i*72:(i+1)*72].min(0)[0],limits[i*72:(i+1)*72].max(0)[1]
        need(lo>=r['low'] and hi<=r['high'],'extrema')


def flat_target(sites,state,mode):
    if state==RAW:return [sites[s]['source'] for s in SITES]
    tag='carried' if mode==2 else 'grid'
    return [sites[s]['targets'][ALL[state]][tag] for s in SITES]


class Grid:
    """Trusted host owns w exclusively. The private kernel assumes this contract."""
    def __init__(self,lib,w,f,mode,sites):
        need(mode in (0,1,2) and not f.flags.writeable and
             w.flags.owndata and not np.shares_memory(w,f),'exclusive arrays')
        self.lib,self.w,self.f,self.mode=lib,w,f,mode
        self.ptr=w.ctypes.data
        self.pos=None
        self.side=self.offset=None
        self.count=0
        start=tick()
        rc,e,b,lim=bounds(lib,w,f,mode)
        need(rc==0,('registration refused',rc))
        self.proof_ns=tick()-start
        compare(e,b,lim,mode,sites)
        self.extrema=[int(lim[:,0].min()),int(lim[:,1].max())]
        e.setflags(write=False)
        self.e=e
        self.leaves=np.empty((3,72,32),'u1')
        self.root=np.empty((4,32),'u1')
        if mode==1:
            self.offset=np.r_[0,np.cumsum((b[:,1]+7)//8)].astype('<u4')
            self.offset.setflags(write=False)
            self.count=int(self.offset[-1])
            self.side=np.zeros(self.count,'u1')
        self.args=(self.e,self.side.ctypes.data if mode==1 else None,
                   self.offset.ctypes.data if mode==1 else None,self.count,self.leaves,self.root)
        self.pos=RAW

    def ref(self):
        h=digest(self.e)
        if self.mode==1:h=digest(h+digest(self.offset)+digest(self.side))
        return owner.reference(self.w,None)[:96]+h

    def change(self,to,registry=None):
        prev=self.pos
        need(prev is not None and type(to) is int and RAW<=to<16 and to!=prev and
             (self.mode!=0 or to!=RAW) and self.w.ctypes.data==self.ptr,'illegal move')
        self.pos=None
        rc=self.lib.bridge_change(self.w,self.f,self.mode,prev,to,*self.args)
        need(rc==0,('commit poisoned',rc))
        stamp=self.root.tobytes()
        if registry is not None:need(stamp==registry[to],'verification failed')
        self.pos=to
        return stamp

    def detail(self):
        return dict(payload=self.w.nbytes,factors=self.f.nbytes,exponents=self.e.nbytes,
                    external=self.count,offset=0 if self.offset is None else self.offset.nbytes,
                    merkle=self.leaves.nbytes+self.root.nbytes,preflight_per_worker=self.lib.bridge_preflight(),
                    entry_exit_per_worker=self.lib.bridge_work(),extrema=self.extrema,
                    bounds_ns=self.proof_ns)

    def check(self,sites):
        need(self.pos is not None,'poisoned')
        need(owner.flat(self.w)==flat_target(sites,self.pos,self.mode),'flat digest')
        if self.pos==RAW and self.mode==1:need(not self.side.any(),'cleared index')
        stamp=self.ref()
        need(stamp==self.root.tobytes(),'independent tree')
        return stamp
