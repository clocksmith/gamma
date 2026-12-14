"""492-byte one-task packets. Decode rows and shears from scratch even on undo."""
from __future__ import annotations
from dataclasses import dataclass
import ctypes as c
from pathlib import Path
import numpy as np
import group_ops as g
import program12 as cl
from program12 import require,sha,HEADER,PIN,CLOCK,W,H,enable

SIZE=492
SITES=g.SITES
# (GQA rather than full, pairing, mode, band count).
PAIRS={'translation':(True,0,0,24),'phase':(True,0,1,24),
       'waves':(True,0,2,24),'combined':(True,0,3,24),'real':(True,0,4,24),
       'wide':(True,0,0,48),'cross':(True,1,3,24),
       'adjacent':(False,0,3,24),'halves':(False,1,3,24),'heads':(False,2,3,24)}
DROP={'minus-phase':2,'minus-waves':1,'minus-both':0}


@dataclass(frozen=True)
class Short:
    site:int
    axis:int
    mode:int
    n:int
    rows:bytes
    terms:bytes
    shift:int=2

    def check(self):
        require(type(self.site)==int and self.site in SITES and self.axis in (0,1),'address')
        require(self.n in (24,48) and self.mode in range(5) and self.shift==2,'operation')
        require(self.n==24 or self.mode==0,'wide mode')
        require(type(self.rows)==bytes and type(self.terms)==bytes and len(self.rows)==self.n and
                len(self.terms)+self.n==144 and 128 not in self.rows+self.terms,'coding')
        if self.n==24:
            for j,b in enumerate(enable(self.mode)):
                if not b:require(not any(self.terms[j::5]),'disabled')
        return self

    def write(self):
        self.check()
        return bytes((self.site,self.axis,self.mode,self.n))+self.rows+self.terms

    def expand(self):
        self.check()
        u=np.repeat(np.frombuffer(self.rows,dtype='i1'),H//self.n)
        k=np.frombuffer(self.terms,dtype='i1').reshape(self.n,-1)
        if self.n==48:k=np.pad(k,((0,0),(3,0)))
        v=k[g.BUCKET//(g.BANDS//self.n)]
        return np.concatenate((u,v.ravel()))


def pack(steps):
    require(tuple(i.site for i in steps)==SITES and
            all(type(i)==Short for i in steps),'fixed sites')
    require(len({(x.axis,x.mode,x.n) for x in steps})==1,'heterogeneous')
    v=HEADER.pack(b'MG12',1,3,SIZE,PIN[:8])+b''.join(q.write() for q in steps)
    return v+sha(v)


def decode(blob):
    require(type(blob)==bytes and len(blob)==SIZE and sha(blob[:-32])==blob[-32:],'492-byte seal')
    if blob[:4]==b'CL12':
        steps=cl.decode(blob)
        require(tuple(k.site for k in steps)==SITES and len({k.axis for k in steps})==1 and
                all(k.mode==3 and k.shift==2 and k.layout==0 for k in steps),'full planes')
        return False,steps
    require(HEADER.unpack_from(blob)==(b'MG12',1,3,SIZE,PIN[:8]),'type')
    out=[]
    for j in range(16,len(blob)-32,148):
        site,a,m,n=blob[j:j+4]
        out.append(Short(site,a,m,n,blob[j+4:j+4+n],blob[j+4+n:j+148]).check())
    require(pack(out)==blob,'repacking')
    return True,tuple(out)


def ablate(blob,mode):
    flag,orig=decode(blob)
    require(flag and mode in (0,1,2) and all(x.axis==0 and x.mode==3 for x in orig),'ablation')
    def mask(t):
        return bytes(q if j%5>=3 or enable(mode)[j%5] else 0 for j,q in enumerate(t))
    return pack([Short(x.site,x.axis,mode,x.n,x.rows,mask(x.terms)) for x in orig])


class Runtime(g.Runtime):
    """One 492-byte instruction at a time. No mixing of the two C entry points."""
    def __init__(self,matrix,lib,mini=False):
        super().__init__(matrix,lib,mini)
        self.full=c.CDLL(str(Path(lib).resolve())).old_cl12_lift
        self.full.argtypes=self.kernel.argtypes
        self.full.restype=self.kernel.restype

    def move(self,wanted):
        with self.lock:
            tick=CLOCK()
            require(type(wanted) in (tuple,list) and len(wanted)<=1 and
                    bool(self.active)!=bool(wanted),'install or remove')
            require(tuple((k,a.ctypes.data,a.shape,a.dtype) for k,a in sorted(self.matrices.items()))==self._spans
                    and all(a.flags.c_contiguous and a.flags.writeable for a in self.matrices.values()),'owner')
            blob,=self.active or wanted
            gqa,steps=decode(blob)
            kernel=self.kernel if gqa else self.full
            program={s.site:cl.Program([(s,1 if wanted else -1)]) for s in steps}
            ready=CLOCK()
            require(cl.anchors(self.matrices)==self.sha,'source changed')
            checked=CLOCK()
            def sweep(write):
                return {i:p._call(kernel,self.matrices[i],0,write) for i,p in program.items()}
            dry=sweep(False)
            ok=CLOCK()
            if any(bad or invalid for bad,invalid,_,_ in dry.values()):raise OverflowError(dry)
            wet=sweep(True)
            finish=CLOCK()
            if wet!=dry:raise RuntimeError('preflight changed')
            self.sha=cl.anchors(self.matrices)
            require(wanted or self.sha==self.root,'restoration')
            self.active=tuple(wanted)
            return dict(states=self.sha,counts=dry,packet_bytes=SIZE*len(self.active),
                    packed_workspace=sum(x.nbytes for x in program.values()),decode_ns=ready-tick,
                    hash_in_ns=checked-ready,pre_ns=ok-checked,write_ns=finish-ok,
                    hash_out_ns=CLOCK()-finish,total_ns=CLOCK()-tick)
