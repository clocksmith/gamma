"""4092-byte coordinate-sharing CL12, eight groups of 128 planes per layer."""
from dataclasses import dataclass
import struct,ctypes
from pathlib import Path
import numpy as np
import program12 as old
from program12 import require,H,W,enable,sha,PIN,CLOCK,anchors,Program

SITES=(11,17,23)
BANDS=192
SIZE=4092
WIDTH=1024
BUCKET=np.array([24*g+24*d//128 for g in range(8) for d in range(128)],dtype=np.int64)
HEADER=struct.Struct('<4sBBH8s')
MARK=struct.Struct('<BBBB')


@dataclass(frozen=True)
class Step:
    site:int
    axis:int
    mode:int
    shift:int
    rows:bytes
    factors:bytes

    def validate(self):
        require(type(self.site)==int and self.site in SITES,'projection')
        require(type(self.axis)==int and self.axis in (0,1),'pairing')
        require(type(self.mode)==int and self.mode in range(len(old.KINDS)),'map')
        require(type(self.shift)==int and 0<=self.shift<=5,'shift')
        require(type(self.rows)==type(self.factors)==bytes and len(self.rows)==384 and
                len(self.factors)==5*BANDS,'length')
        require(max(self.rows[288:])<=127,'row magnitudes')
        for j,state in enumerate(enable(self.mode)):
            if not state:require(not any(self.factors[j::5]),'disabled coefficient')
        return self

    def expand(self):
        self.validate()
        signs=np.unpackbits(np.frombuffer(self.rows[:288],dtype='u1'),bitorder='little').astype('i1')
        mag=np.frombuffer(self.rows[288:],dtype='i1')
        f=np.frombuffer(self.factors,dtype='i1').reshape(BANDS,5)
        return np.concatenate(((1-2*signs)*np.repeat(mag,24),f[BUCKET].reshape(-1)))

    def write(self):
        self.validate()
        return MARK.pack(self.site,self.axis,self.mode,self.shift)+self.rows+self.factors


def encode(steps):
    require(tuple(s.site for s in steps)==SITES and all(type(s)==Step for s in steps),'site order')
    s=HEADER.pack(b'GS12',1,3,SIZE,PIN[:8])+b''.join(k.write() for k in steps)
    require(len(s)+32==SIZE,'packet size')
    return s+sha(s)


def decode(raw):
    require(type(raw)==bytes and len(raw)==SIZE and sha(raw[:-32])==raw[-32:],'digest')
    require(HEADER.unpack_from(raw)==(b'GS12',1,3,SIZE,PIN[:8]),'checkpoint or version')
    steps=[]
    j=HEADER.size
    for _ in SITES:
        info=MARK.unpack_from(raw,j)
        j+=MARK.size
        steps.append(Step(*info,raw[j:j+384],raw[j+384:j+1344]).validate())
        j+=1344
    require(j+32==SIZE and encode(steps)==raw,'re-encoding')
    return tuple(steps)


def ablate(raw,mode):
    """Do not change any surviving parameter."""
    require(mode in (0,1,2) and all(s.mode==3 for s in decode(raw)),'ablation')
    steps=[]
    for s in decode(raw):
        f=bytes(v if i%5>=3 or enable(mode)[i%5] else 0 for i,v in enumerate(s.factors))
        steps.append(Step(s.site,s.axis,mode,s.shift,s.rows,f))
    return encode(steps)


class Runtime(old.Runtime):
    """Atomic for cooperating clients. Preflight and commit are distinct sweeps."""
    def __init__(self,matrices,path,mini=False):
        require(tuple(sorted(matrices))==SITES,'three sites')
        super().__init__(matrices,path,mini)
        require(hasattr(ctypes.CDLL(str(Path(path).resolve())),'old_cl12_lift'),
                'wrong implementation')

    def move(self,wanted):
        with self.lock:
            start=CLOCK()
            require(type(wanted) in (tuple,list) and all(type(v)==bytes for v in wanted),'immutable inputs')
            wanted=tuple(wanted)
            require(len(wanted)<=7 and len(set(wanted))==len(wanted),'menu')
            require(self._spans==tuple((k,v.ctypes.data,v.shape,v.dtype) for k,v in sorted(self.matrices.items()))
                and all(x.flags.writeable and x.flags.c_contiguous for x in self.matrices.values()),'buffer changed')
            old_stack=self.active
            same=0
            while same<min(len(wanted),len(old_stack)) and old_stack[same]==wanted[same]:same+=1
            plan={}
            for group,sgn in ((reversed(old_stack[same:]),-1),(wanted[same:],1)):
                for packet in group:
                    for ins in decode(packet):plan.setdefault(ins.site,[]).append((ins,sgn))
            work={k:Program(seq) for k,seq in plan.items()}
            ready=CLOCK()
            require(anchors(self.matrices)==self.sha,'unexpected change')
            checked=CLOCK()
            def sweep(commit):
                return {k:f._call(self.kernel,self.matrices[k],False,commit) for k,f in work.items()}
            dry=sweep(False)
            ok=CLOCK()
            if any(a or b for a,b,_,_ in dry.values()):raise OverflowError(dry)
            wet=sweep(True)
            finish=CLOCK()
            if wet!=dry:raise RuntimeError('exclusive ownership violated')
            self.sha=anchors(self.matrices)
            if not wanted and self.sha!=self.root:raise RuntimeError('restoration failed')
            self.active=wanted
            end=CLOCK()
            return dict(source_count=len(old_stack),count=len(wanted),states=self.sha,
                        packet_bytes=sum(map(len,wanted)),steps=sum(map(len,plan.values())),
                        packed_workspace=sum(v.nbytes for v in work.values()),
                        counts=dry,decode_ns=ready-start,hash_in_ns=checked-ready,pre_ns=ok-checked,
                        write_ns=finish-ok,hash_out_ns=end-finish,total_ns=end-start)
