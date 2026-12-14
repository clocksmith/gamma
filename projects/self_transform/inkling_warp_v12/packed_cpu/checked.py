"""Three-site CPU deployment. The caller is the only owner of these matrices."""
from __future__ import annotations
import ctypes as c
from pathlib import Path
import hashlib as hl, struct, threading
import numpy as np
import program12 as cl

CHUNK=16
CLOCK=cl.CLOCK
PREFIX=b'Inkling/CL12/FP32/16\x00'


def independent_tree(matrix):
    result=bytearray(PREFIX)
    for k,x in sorted(matrix.items()):
        result.extend(struct.pack('<BII',k,*x.shape))
        for i in range(0,len(x),CHUNK):result.extend(cl.sha(memoryview(x[i:i+CHUNK]).cast('B')))
    return hl.sha256(result).hexdigest()


def component(x):
    q=np.frombuffer(x,dtype=np.int8)
    return max(int(q.max()),-int(q.min()))


def bound(x,m):
    """Symmetric absolute bounds on both coordinates. Ignore exemptions conservatively."""
    f=x.factors
    a,b,d,u,v=(component(f[j::5]) for j in range(5))
    y=m
    scale=component(x.rows)<<x.shift
    def increment(size,coef):
        return (size*coef+16383)//16384
    t=a*16
    if x.mode in (1,3,4):
        if x.mode==4:sine,last=b*16,d*16
        else:
            denom=16384**2+t*t
            sine=(2*t*16384**2+denom//2)//denom
            last=t
        m+=increment(y,t)
        y+=increment(m,sine)
        m+=increment(y,last)
    if x.mode in (2,3):
        m+=b*256
        y+=d*256
    return max(m+scale*u,y+scale*v)


def flat_program(sequence):
    return tuple(cl.sha(r).hex() for r in sequence)


class Checked:
    """The expected destination trees come from separately executed reference moves."""
    def __init__(self,matrix,path,roots,full_check=True,small=False):
        api=c.CDLL(str(Path(path).resolve()))
        self.tree=api.fp_tree
        self.tree.argtypes=[c.c_void_p,c.c_int,c.c_void_p]
        self.write=api.fp_write
        self.write.argtypes=[c.c_void_p,c.c_int,c.c_int,c.POINTER(cl._Op),c.c_void_p]
        high=api.fp_max
        high.argtypes=[c.c_void_p,c.c_int]
        for q in (self.tree,self.write,high):q.restype=c.c_int
        self.vector=api.vector_level()
        self.ref=cl.Runtime(matrix,path,mini=small)
        self.arrays=self.ref.matrices
        self.lock=threading.RLock()
        self.high={}
        self.parts={}
        self.frames={}
        for k,x in sorted(self.arrays.items()):
            cl.require(0<=k<24 and x.shape[0]%CHUNK==0 and x.shape[1]==3072,'geometry')
            self.high[k]=high(x.ctypes.data,len(x))
            cl.require(self.high[k]>=0,'nonfinite startup')
            self.parts[k]=np.empty((len(x)//CHUNK,32),dtype=np.uint8)
            self.frames[k]=struct.pack('<BII',k,*x.shape)
        self.orig=self.ref.root
        self.active=()
        self.roots=dict(roots)
        self.full=full_check
        self.healthy=False
        actual=self.check()
        cl.require(actual==self.roots.get(())==independent_tree(matrix),'bad opening tree')
        self.sha=actual
        self.healthy=True

    def collect(self):
        h=hl.sha256(PREFIX)
        for k,v in self.parts.items():
            h.update(self.frames[k])
            h.update(memoryview(v).cast('B'))
        return h.hexdigest()

    def check(self):
        for k,x in self.arrays.items():
            cl.require(self.tree(x.ctypes.data,len(x),self.parts[k].ctypes.data)==0,'input tree')
        return self.collect()

    def final(self):
        with self.lock:
            cl.require(self.healthy and not self.active and self.sha==self.roots[()],'incomplete execution')
            cl.require(self.sha==independent_tree(self.arrays) and self.orig==cl.anchors(self.arrays),'final bytes')
            return self.orig

    def move(self,state):
        with self.lock:
            start=CLOCK()
            cl.require(self.healthy and type(state) in (tuple,list) and all(type(x)==bytes for x in state),'writer')
            state=tuple(state)
            cl.require(len(set(state))==len(state)<=7,'program list')
            old=self.active
            cl.require(old!=state,'empty change')
            xref=self.ref
            cl.require(xref._spans==tuple((k,a.ctypes.data,a.shape,a.dtype) for k,a in sorted(self.arrays.items()))
                       and all(a.flags.writeable and a.flags.c_contiguous for a in self.arrays.values()),'word buffer')
            p=0
            while p<min(len(state),len(old)) and old[p]==state[p]:p+=1
            spec={z:cl.decode(z) for z in dict.fromkeys(old+state)}
            # Bound every prefix from the known startup maxima,
            # never from the possibly smaller edited maximum.
            worst=self.high.copy()
            proof=True
            for z in state:
                for op in spec[z]:
                    cl.require(op.site in self.arrays,'unknown projection')
                    worst[op.site]=bound(op,worst[op.site])
                    if worst[op.site]>=cl.LIMIT:proof=False
            seq={}
            for todo,sign in ((reversed(old[p:]),-1),(state[p:],1)):
                for z in todo:
                    for op in spec[z]:seq.setdefault(op.site,[]).append((op,sign))
            programs={k:cl.Program(v) for k,v in seq.items()}
            index=flat_program(state)
            cl.require(index in self.roots,'unverified destination')
            expected=self.roots[index]
            ready=CLOCK()
            if self.full and self.check()!=self.sha:
                self.healthy=False
                raise RuntimeError('unexpected writer')
            inspected=CLOCK()
            if not proof:
                dry={k:v._call(xref.kernel,self.arrays[k],0,False) for k,v in programs.items()}
                if any(bad or inv for bad,inv,_,_ in dry.values()):raise OverflowError(dry)
            cleared=CLOCK()
            self.healthy=False
            for k,x in self.arrays.items():
                out=self.parts[k].ctypes.data
                if k in programs:
                    prog=programs[k]
                    rc=self.write(x.ctypes.data,len(x),len(prog.operations),prog.operations,out)
                elif not self.full:rc=self.tree(x.ctypes.data,len(x),out)
                else:rc=0
                if rc!=0:raise RuntimeError('incomplete commit')
            committed=CLOCK()
            sha=self.collect()
            if sha!=expected:raise RuntimeError('bad destination')
            self.active=state
            self.sha=sha
            self.healthy=True
            return dict(digest=sha,static=proof,stack=len(old),next=len(state),
                encoded=sum(len(z) for z in state),params=sum(v.nbytes for v in programs.values()),
                prepare_ns=ready-start,input_ns=inspected-ready,preflight_ns=cleared-inspected,
                write_and_leaf_ns=committed-cleared,total_ns=CLOCK()-start)
