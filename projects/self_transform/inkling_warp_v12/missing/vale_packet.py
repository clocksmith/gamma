"""4092-byte fits. No reserved term bytes in any independent family."""
from dataclasses import dataclass
from typing import NamedTuple
import numpy as np
from program12 import H,W,HEADER,PIN,CLOCK,Program,anchors,require,sha
import group_ops as gs

SITES=gs.SITES
SIZE=4092
SPAN=768

class Rule(NamedTuple):
    mode:int
    fields:tuple
    spans:int
    bands:int
    rows:bool

# Operation columns mean angle, wave-x, wave-y, shift-x and shift-y.
# Real uses the first three bytes as independent linear shears.
RULES={
    'shift':Rule(0,(3,4),1,480,True),
    'turn':Rule(1,(0,),3,448,False),
    'wave':Rule(2,(1,2),3,224,False),
    'turn-shift':Rule(1,(0,3,4),1,320,True),
    'wave-shift':Rule(2,(1,2,3,4),1,240,True),
    'both':Rule(3,(0,1,2,3,4),1,192,True),
    'real':Rule(4,(0,1,2,3,4),1,192,True),
}
for rule in RULES.values():
    require(384*rule.rows+rule.bands*rule.spans*len(rule.fields)==1344,'payload')
DROPS={'no-turn':(2,(0,)),'no-wave':(1,(1,2)),'no-both':(0,(0,1,2))}
ARMS=tuple(RULES)
NAMES=ARMS+tuple(DROPS)

def bands(m):
    require(0<m<=1024 and m%8==0,'bands')
    per=m//8
    return ((np.arange(8)*per)[:,None]+np.arange(128)*per//128).ravel()

def rule(name):
    return RULES['both' if name in DROPS else name]


@dataclass(frozen=True)
class Section:
    mode:int
    shift:int
    rows:bytes
    table:bytes
    axis:int=0

    def expand(self):
        a=np.frombuffer(self.rows,dtype='i1')
        require(a.shape==(H,) and len(self.table)==5120,'expanded')
        return np.concatenate((a,np.frombuffer(self.table,dtype='i1')))


@dataclass(frozen=True)
class Instruction:
    site:int
    name:str
    shift:int
    values:bytes

    def check(self):
        require(type(self.name)==str and self.name in NAMES,'operation')
        r=rule(self.name)
        require(type(self.site)==int and self.site in SITES and type(self.values)==bytes
                and len(self.values)==1344,'address or length')
        require(type(self.shift)==int and (0<=self.shift<=5 if self.name=='shift' else self.shift==2),'gain')
        offset=384 if r.rows else 0
        if offset:require(max(self.values[288:384])<128,'magnitude')
        require(128 not in self.values[offset:],'asymmetric coefficient')
        if self.name in DROPS:
            for k in DROPS[self.name][1]:
                require(not any(self.values[offset+k::5]),'dropped coefficient')
        return self

    def record(self):
        self.check()
        return bytes((self.site,NAMES.index(self.name),self.shift,0))+self.values

    def sections(self):
        self.check()
        r=rule(self.name)
        rows=np.zeros(H,dtype='i1')
        if r.rows:
            sign=np.unpackbits(np.frombuffer(self.values[:288],'u1'),bitorder='little').astype('i1')
            rows=(1-2*sign)*np.repeat(np.frombuffer(self.values[288:384],'i1'),24)
        mode=DROPS[self.name][0] if self.name in DROPS else r.mode
        data=np.frombuffer(self.values[384 if r.rows else 0:],'i1').reshape(r.spans,r.bands,-1)
        out=[]
        for block in data:
            expanded=np.zeros((1024,5),dtype='i1')
            expanded[:,list(r.fields)]=block[bands(r.bands)]
            out.append(Section(mode,self.shift,rows.tobytes(),expanded.tobytes()))
        return tuple(out)


def encode(steps):
    require(type(steps) in (tuple,list) and tuple(x.site for x in steps)==SITES and
            all(type(x)==Instruction for x in steps) and len({s.name for s in steps})==1,'three-site program')
    raw=HEADER.pack(b'MI12',1,3,SIZE,PIN[:8])+b''.join(x.record() for x in steps)
    require(len(raw)+32==SIZE,'full packet')
    return raw+sha(raw)


def decode(blob):
    require(type(blob)==bytes and len(blob)==SIZE and sha(blob[:-32])==blob[-32:],'digest')
    require(HEADER.unpack_from(blob)==(b'MI12',1,3,SIZE,PIN[:8]),'model')
    out=[]
    for j in range(16,SIZE-32,1348):
        k,kind,p,z=blob[j:j+4]
        require(kind<len(NAMES) and z==0,'header')
        out.append(Instruction(k,NAMES[kind],p,blob[j+4:j+1348]).check())
    require(encode(out)==blob,'canonical')
    return tuple(out)


def remove(blob,drop):
    require(drop in DROPS,'removal')
    pieces=[]
    for op in decode(blob):
        require(op.name=='both','parent')
        cut=DROPS[drop][1]
        data=op.values[:384]+bytes(v if j%5 not in cut else 0 for j,v in enumerate(op.values[384:]))
        pieces.append(Instruction(op.site,drop,op.shift,data))
    return encode(pieces)


class Runtime(gs.Runtime):
    """Exclusive CPU owner. Ensure preflight on all sites before the first store."""
    def move(self,wanted):
        with self.lock:
            begin=CLOCK()
            require(type(wanted) in (tuple,list) and len(wanted)<=1 and
                    bool(self.active)!=bool(wanted),'single install or removal')
            require(self._spans==tuple((k,a.ctypes.data,a.shape,a.dtype) for k,a in sorted(self.matrices.items()))
                    and all(a.flags.writeable and a.flags.c_contiguous and a.shape==(H,W) for a in self.matrices.values()),
                    'buffer changed')
            blob,=wanted or self.active
            sign=1 if wanted else -1
            plan={}
            for op in decode(blob):
                parts=op.sections()
                span=H//len(parts)
                plan[op.site]=[(slice(j*span,(j+1)*span),Program([(s,sign)])) for j,s in enumerate(parts)]
            ready=CLOCK()
            require(anchors(self.matrices)==self.sha,'unexpected source')
            checked=CLOCK()
            def sweep(store):
                counts={}
                for k,pairs in plan.items():
                    results=[p._call(self.kernel,self.matrices[k][sl],False,store) for sl,p in pairs]
                    counts[k]=tuple(map(sum,zip(*results,strict=True)))
                return counts
            dry=sweep(False)
            ok=CLOCK()
            if any(bad or invalid for bad,invalid,_,_ in dry.values()):raise OverflowError(dry)
            wet=sweep(True)
            written=CLOCK()
            if wet!=dry:raise RuntimeError('exclusive ownership')
            self.sha=anchors(self.matrices)
            if not wanted:require(self.sha==self.root,'restoration failed')
            self.active=tuple(wanted)
            end=CLOCK()
            return dict(states=self.sha,counts=wet,packet_bytes=SIZE*len(wanted),
                packed_workspace=sum(p.nbytes for block in plan.values() for _,p in block),
                decode_ns=ready-begin,hash_in_ns=checked-ready,pre_ns=ok-checked,write_ns=written-ok,
                hash_out_ns=end-written,total_ns=end-begin)
