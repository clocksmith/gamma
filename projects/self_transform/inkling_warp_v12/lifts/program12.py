"""One authoritative live FP32 matrix per site. The host owns it exclusively."""
from __future__ import annotations
import ctypes as c
import hashlib, struct, time, threading
from dataclasses import dataclass
from pathlib import Path
import numpy as np

H=2304
W=3072
GRID=1<<23
LIMIT=1<<24
MASK=(1,64,128)
OPTIONS=((24,24),(H,W//2),(96,96),(384,384),(768,768),(H,384))
KINDS=('shift','turn','wave','both','real')
HEADER=struct.Struct('<4sBBH8s')
STEP=struct.Struct('<BBBB')
PIN=bytes.fromhex('ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17')
CYCLE='0b615484942421b296c6a1f7fdf80afd3cab2ae292a06a97a8c6244aab607ab6'
CLOCK=time.perf_counter_ns
MAX_OPS=15


def require(condition,why):
    if not condition:raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).digest()


def sites(site):
    return site&31,'self_attn.'+('q' if site&32 else 'o')+'_proj.linear.weight'


def enable(mode):
    return ((False,False,False),(True,False,False),(False,True,True),
            (True,True,True),(True,True,True))[mode]


def planes(axis):
    mask=MASK[axis]
    x=np.arange(W,dtype=np.int64)
    lo=x[(x&mask)==0]
    return lo,lo+mask


@dataclass(frozen=True)
class Step:
    site:int
    axis:int
    mode:int
    shift:int
    layout:int
    rows:bytes
    factors:bytes

    def validate(self):
        require(type(self.site)==int and 0<=self.site<64 and self.site&31<24,'site')
        require(type(self.axis)==int and self.axis in range(3),'axis')
        require(type(self.mode)==int and self.mode in range(len(KINDS)),'mode')
        require(type(self.shift)==int and 0<=self.shift<=5,'gain')
        require(type(self.layout)==int and self.layout in range(len(OPTIONS)),'layout')
        n,m=OPTIONS[self.layout]
        require(type(self.rows)==type(self.factors)==bytes and len(self.rows)==n and len(self.factors)==5*m,
                'coefficient count')
        for i,on in enumerate(enable(self.mode)):
            if not on:require(not any(self.factors[i::5]),'noncanonical term')
        return self

    def expand(self):
        self.validate()
        n,m=OPTIONS[self.layout]
        a=np.frombuffer(self.rows,dtype='i1')
        b=np.frombuffer(self.factors,dtype='i1').reshape(m,5)
        return np.concatenate((np.repeat(a,H//n),np.repeat(b,W//(2*m),axis=0).reshape(-1)))

    def write(self):
        self.validate()
        return STEP.pack(self.site,4*self.mode+self.axis,self.shift,self.layout)+self.rows+self.factors


def encode(steps):
    require(1<=len(steps)<=12 and len({s.site for s in steps})==len(steps),'duplicate or missing sites')
    body=b''.join(s.write() for s in steps)
    raw=HEADER.pack(b'CL12',1,len(steps),0,PIN[:8])+body
    return raw+sha(raw)


def decode(raw):
    require(type(raw)==bytes and 52<=len(raw)<=120000 and raw[-32:]==sha(raw[:-32]),'packet hash or size')
    magic,v,num,res,base=HEADER.unpack_from(raw)
    require((magic,v,res,base)==(b'CL12',1,0,PIN[:8]) and 1<=num<=12,'format')
    p=HEADER.size
    result=[]
    for _ in range(num):
        require(p+4<=len(raw)-32,'truncated')
        site,kind,shift,layout=STEP.unpack_from(raw,p)
        require(layout<len(OPTIONS),'layout number')
        n,m=OPTIONS[layout]
        p+=4
        result.append(Step(site,kind%4,kind//4,shift,layout,raw[p:p+n],raw[p+n:p+n+5*m]).validate())
        p+=n+5*m
    require(p==len(raw)-32 and encode(result)==raw,'noncanonical packet')
    return tuple(result)


class _Op(c.Structure):
    _fields_=[(k,c.c_int32) for k in ('axis','mode','shift','sign')]+[('coeff',c.c_void_p)]


def load_kernel(path):
    lib=c.CDLL(str(Path(path).resolve()))
    f=lib.lift
    f.restype=c.c_int
    f.argtypes=[c.c_void_p,c.c_int,c.c_int,c.c_int,c.POINTER(_Op),c.c_int,c.POINTER(c.c_int64)]
    return f


class Program:
    def __init__(self,items):
        require(1<=len(items)<=MAX_OPS,'sequence length')
        self.keep=[s.expand() for s,sign in items]
        self.operations=(_Op*len(items))(*(
            _Op(s.axis,s.mode,s.shift,sign,p.ctypes.data) for (s,sign),p in zip(items,self.keep)))
        self.nbytes=c.sizeof(self.operations)+sum(z.nbytes for z in self.keep)

    def _call(self,kernel,x,query,commit):
        h=x.shape[int(query)]
        output=(c.c_int64*4)()
        answer=kernel(x.ctypes.data,int(query),h,len(self.operations),self.operations,int(commit),output)
        require(answer>=0,'preflight ABI')
        return tuple(output)


def anchors(matrices):
    h=hashlib.sha256(b'Inkling explicit FP32 grid 1\0')
    for k,a in sorted(matrices.items()):
        h.update(struct.pack('<BII',k,*a.shape))
        h.update(memoryview(a).cast('B'))
    return h.hexdigest()


class Runtime:
    """Single cooperating writer and synchronous readers. Never expose arrays to concurrent writers."""
    def __init__(self,matrices,path,mini=False):
        self.kernel=load_kernel(path)
        self.lock=threading.RLock()
        self.matrices=dict(matrices)
        spans=[]
        for k,x in self.matrices.items():
            require(type(k)==int and 0<=k<64 and k&31<24,'site')
            require(isinstance(x,np.ndarray) and x.dtype==np.float32 and x.ndim==2 and
                    x.flags.c_contiguous and x.flags.writeable and x.flags.aligned,'matrix')
            h=x.shape[int(bool(k&32))]
            require(x.shape[1-int(bool(k&32))]==W and (1<=h<=H if mini else h==H),'geometry')
            spans.append((x.ctypes.data,x.ctypes.data+x.nbytes))
        spans.sort()
        require(spans and all(i[1]<=j[0] for i,j in zip(spans,spans[1:])),'site collision')
        self._spans=tuple((k,a.ctypes.data,a.shape,a.dtype) for k,a in sorted(self.matrices.items()))
        self.active=()
        self.root=anchors(self.matrices)
        self.sha=self.root

    def move(self,wanted):
        with self.lock:
            start=CLOCK()
            require(type(wanted) in (tuple,list) and all(type(p)==bytes for p in wanted),'immutable packets')
            wanted=tuple(wanted)
            require(len(wanted)<=7 and len(set(wanted))==len(wanted),'menu')
            require(tuple((k,a.ctypes.data,a.shape,a.dtype) for k,a in sorted(self.matrices.items()))==
                    self._spans and all(a.flags.writeable and a.flags.c_contiguous for a in self.matrices.values()),
                    'deployment changed')
            old=self.active
            i=0
            while i<min(len(wanted),len(old)) and old[i]==wanted[i]:i+=1
            ops={}
            for group,sign in ((reversed(old[i:]),-1),(wanted[i:],1)):
                for p in group:
                    for op in decode(p):
                        require(op.site in self.matrices,'unknown site')
                        ops.setdefault(op.site,[]).append((op,sign))
            work={k:Program(v) for k,v in ops.items()}
            ready=CLOCK()
            require(anchors(self.matrices)==self.sha,'unexpected word change')
            checked=CLOCK()
            def sweep(commit):
                return {k:v._call(self.kernel,self.matrices[k],bool(k&32),commit) for k,v in work.items()}
            dry=sweep(False)
            ok=CLOCK()
            if any(a or b for a,b,_,_ in dry.values()):raise OverflowError(dry)
            wet=sweep(True)
            finish=CLOCK()
            if wet!=dry:raise RuntimeError('exclusive ownership or deterministic execution violated')
            self.sha=anchors(self.matrices)
            if not wanted and self.sha!=self.root:raise RuntimeError('restoration failed')
            self.active=wanted
            end=CLOCK()
            return dict(source_count=len(old),count=len(wanted),states=self.sha,
                        packet_bytes=sum(map(len,wanted)),steps=sum(map(len,ops.values())),
                        packed_workspace=sum(v.nbytes for v in work.values()),
                        counts=dry,decode_ns=ready-start,hash_in_ns=checked-ready,pre_ns=ok-checked,
                        write_ns=finish-ok,hash_out_ns=end-finish,total_ns=end-start)
