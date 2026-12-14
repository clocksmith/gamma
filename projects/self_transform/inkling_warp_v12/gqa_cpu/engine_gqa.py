"""The same checked transition as packed_cpu, with the GS12 decoder."""
from __future__ import annotations
from pathlib import Path
import ctypes
import program12 as cl
from checked import Checked,CLOCK,flat_program,bound,independent_tree
import group_ops as g
from program12 import require


def reference(data,path,states):
    """Each registration begins and ends on the only three startup matrices."""
    rt=g.Runtime(data,path,mini=len(data[11])!=cl.H)
    roots={():independent_tree(data)}
    for state in states:
        index=flat_program(state)
        if index in roots:continue
        rt.move(state)
        roots[index]=independent_tree(data)
        rt.move([])
        require(rt.sha==rt.root,'registration undo')
    return roots


class Engine(Checked):
    def __init__(self,matrix,path,roots,both=False,small=False):
        require(tuple(sorted(matrix))==g.SITES,'sites')
        require(hasattr(ctypes.CDLL(str(Path(path).resolve())),'old_cl12_lift'),'backend')
        super().__init__(matrix,path,roots,both,small)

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
            spec={z:g.decode(z) for z in dict.fromkeys(old+state)}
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
            return dict(digest=sha,static=proof,operations=len(old)+len(state)-2*p,stack=len(old),next=len(state),
                encoded=sum(len(z) for z in state),params=sum(v.nbytes for v in programs.values()),
                prepare_ns=ready-start,input_ns=inspected-ready,preflight_ns=cleared-inspected,
                write_and_leaf_ns=committed-cleared,total_ns=CLOCK()-start)
