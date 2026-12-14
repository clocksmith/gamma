"""Accelerated binary16 edit path with a checked, process-local state registry."""
from __future__ import annotations
import ctypes as c
import hashlib,sys,os,json
from pathlib import Path
import numpy as np
import live

HERE=Path(__file__).parent.resolve()
check=live.require
tick=live.tick
SEG=6
SLOT=4104
SITES=('11','17','23')
ELEMENTS=3*2304*3072
WORDS=(3,2304,3072)
ALL=[''.join(tag for j,tag in enumerate(live.TAGS) if mask&(1<<j)) for mask in range(16)]


def read(path):return json.loads(Path(path).read_bytes())


def native():
    lib=c.PyDLL(os.environ['LIB_FAST'])
    for name in ['fast_bytes','reference_bytes','slices_bytes','team','width_fast']:
        fun=getattr(lib,name)
        fun.argtypes=[]
        fun.restype=c.c_size_t if name.endswith('bytes') else c.c_int
    def a(t,shape,write=True):
        return np.ctypeslib.ndpointer(dtype=t,shape=shape,
          flags='C_CONTIGUOUS,ALIGNED'+(',WRITEABLE' if write else ''))
    weights=a('<u2',WORDS)
    factors=a('<f4',(4,3,21504),False)
    index=c.c_void_p
    leaves=a('u1',(3,72,32))
    root=a('u1',(4,32))
    i=c.c_int
    lib.validate_row.argtypes=[a('<u2',(3072,),False),a('<f4',(3072,),False),i,c.POINTER(i)]
    lib.registration.argtypes=[weights,factors,i,i,index,leaves,root,a('<u4',(SEG,))]
    lib.fingerprint.argtypes=[weights,i,index,leaves,root]
    lib.fingerprint.restype=None
    lib.transfer_checked.argtypes=[weights,factors,i,i,i,index,index,leaves,root]
    for fn in [lib.validate_row,lib.registration,lib.transfer_checked]:fn.restype=i
    check(lib.slices_bytes()==SEG*SLOT,'index layout')
    return lib


def flat(x):
    return [hashlib.sha256(memoryview(m).cast('B')).hexdigest() for m in x]


def lengths(x):
    return [int.from_bytes(memoryview(k[:8]),'little') for k in x]


def reference(x,index):
    # Independent implementation of the tree. Never retain a projection.
    output=[]
    for site in x:
        leaves=[hashlib.sha256(memoryview(site[p:p+32]).cast('B')).digest() for p in range(0,2304,32)]
        output.append(hashlib.sha256(b''.join(leaves)).digest())
    output.append(hashlib.sha256(memoryview(index).cast('B')).digest() if index is not None else bytes(32))
    return b''.join(output)


def expected():
    q=read(HERE/'../narrow_merge/direct.json')
    out=[{'':[q['roots'][s] for s in SITES]} for _ in range(2)]
    for s in SITES:
        for name in ALL[1:]:
            r=q['sites'][s][name]['fp16']
            check(r['failed_rows']==0 and r['min_margin']>=2948,'scope')
            for j,key in enumerate(('encoded','ordinary')):
                out[j].setdefault(name,[]).append(r[key])
    return out


class Owner:
    """One exclusive owner. Invalidate on any failed validation. Every update
    goes through a caller holding the GIL. No tensor retains this array."""
    def __init__(self,api,x,f,mode,anchors):
        self.api=api
        self.x=x
        self.f=f
        self.mode=mode
        self.where=x.ctypes.data
        self.root=np.empty((4,32),'u1')
        self.leaves=np.empty((3,72,32),'u1')
        self.margins=np.zeros(SEG,'<u4')
        self.a=np.zeros((SEG,SLOT),'u1') if mode else None
        self.b=np.zeros_like(self.a) if mode else None
        self.anchors=anchors
        self.states={}
        self.state=''
        self.ready=False
        self.registry={}
        self._register()

    @staticmethod
    def side(buf):
        if buf is None:return None
        check(buf.dtype=='u1' and buf.shape==(SEG,SLOT) and buf.flags.c_contiguous and
              buf.flags.writeable and buf.ctypes.data%8==0,'stream buffer')
        return buf.ctypes.data

    def _hash(self):
        self.api.fingerprint(self.x,self.mode,self.side(self.a),self.leaves,self.root)
        return self.root.tobytes()

    def _register(self):
        start=tick()
        root=self._hash()
        check(flat(self.x)==self.anchors[''] and root==reference(self.x,self.a),'root')
        self.states['']=root
        self.registry['']=dict(hash=root.hex(),flat=self.anchors[''],sizes=[0]*SEG)
        self.root_ns=tick()-start
        for t in ALL[1:]:
            first=tick()
            code=self.api.registration(self.x,self.f,self.mode,live.tag(t),self.side(self.b),self.leaves,self.root,self.margins)
            check(code==0 and self.margins.min()>=2948,'preflight '+t+' '+str(code))
            self.states[t]=self.root.tobytes()
            sizes=lengths(self.b) if self.mode else [0]*SEG
            if self.mode:self.b.fill(0)
            ready=tick()
            self._change(t,True)
            check(flat(self.x)==self.anchors[t],'direct FP16 hash '+t)
            check(self.states[t]==reference(self.x,self.a),'independent tree '+t)
            if self.mode:check(sizes==lengths(self.a),'stream length')
            self._change('',True)
            check(flat(self.x)==self.anchors[''],'return BF16')
            self.registry[t]=dict(hash=self.states[t].hex(),flat=self.anchors[t],sizes=sizes,
                margin=[int(v) for v in self.margins],proof_ns=ready-first,rehearsal_ns=tick()-ready)
        self.ns=tick()-start
        self.ready=True

    def _change(self,target,audit):
        old=self.state
        check(type(old)==str and old!=target and target in self.states,'unregistered transition')
        begin=tick()
        self.state=None
        if audit:check(self._hash()==self.states[old],'initial ownership')
        enter=tick()
        result=self.api.transfer_checked(self.x,self.f,live.tag(old),live.tag(target),
                                        self.mode,self.side(self.a),self.side(self.b),self.leaves,self.root)
        check(result==0 and self.root.tobytes()==self.states[target] and
              self.x.ctypes.data==self.where,'state change '+str((old,target,result)))
        self.a,self.b=self.b,self.a
        self.state=target
        return enter-begin

    def move(self,target,audit):
        check(self.ready,'not registered')
        return self._change(target,audit)

    def close(self):
        check(self.state=='' and self._hash()==self.states[''] and flat(self.x)==self.anchors[''],'end')
        if self.mode:check(not self.a.any() and not self.b.any(),'retained indices')
        self.ready=False
