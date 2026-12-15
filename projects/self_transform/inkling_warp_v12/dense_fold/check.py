"""Mutate one 42,467,328-byte allocation and compare each state to the pinned NumPy calculation."""
from __future__ import annotations
import ctypes as ct
import json,os,platform,sys
import numpy as np
from holder import ALL,RAW,SITES,Grid,digest,live,load,native,need,owner,read,tick
from trajectory import schedule


def array(t,shape,write=False):
    return np.ctypeslib.ndpointer(dtype=t,shape=shape,
        flags='C_CONTIGUOUS,ALIGNED'+(',WRITEABLE' if write else ''))


def bind():
    lib=native()
    weights=array('<u2',owner.WORDS,True)
    factors=array('<f4',(4,3,21504))
    tag=(3,2304)
    lib.dense_check.argtypes=[weights,factors,array('u1',tag,True),
                              array('<u4',(216,3),True),array('<i4',(216,2),True)]
    lib.dense_move.argtypes=[weights,factors,ct.c_int,ct.c_int,array('u1',tag),
                             array('u1',(3,72,32),True),array('u1',(4,32),True)]
    lib.dense_check.restype=lib.dense_move.restype=ct.c_int
    dll=ct.PyDLL(os.environ['GRID_LIB']+'.dot')
    for f,meta in [(dll.grid16,'i1'),(dll.folded16,'u1')]:
        f.argtypes=[array('<u2',(2304,3072)),array(meta,(2304,)),ct.c_int,
                    array('<f4',None),ct.c_int,ct.c_int,ct.c_int,array('<f4',None,True)]
        f.restype=ct.c_int
    need(dll.readers()==lib.team() and dll.wide16()==lib.width_fast(),'same team')
    return lib,dll


def check_tag(e,counts,ranges,traces):
    for j,layer in enumerate(SITES):
        ref=traces[layer]
        need(digest(e[j]).hex()==ref['directory'],'row tags')
        for k,r in enumerate(ref['records']):
            need(list(counts[j*72+k])==[r['capacity'],r['bits'],r['marked_rows']],'block')
            need(list(ranges[j*72+k])==[r['low'],r['high']],'range')


class Fold:
    def __init__(self,lib,w,f,refs):
        need(w.flags.owndata and not f.flags.writeable and not np.shares_memory(w,f),'ownership')
        self.w,self.f,self.lib=w,f,lib
        self.ptr=w.ctypes.data
        self.pos=None
        e=np.empty((3,2304),'u1')
        book=np.empty((216,3),'<u4')
        ranges=np.empty((216,2),'<i4')
        start=tick()
        rc=lib.dense_check(w,f,e,book,ranges)
        self.proof_ns=tick()-start
        need(rc==0,('registration',rc))
        check_tag(e,book,ranges,refs)
        e.setflags(write=False)
        self.e=e
        self.leaves=np.empty((3,72,32),'u1')
        self.root=np.empty((4,32),'u1')
        self.pos=RAW

    def ref(self):
        return owner.reference(self.w,self.e)

    def change(self,to,registry=None):
        prev=self.pos
        need(prev is not None and type(to) is int and RAW<=to<16 and to!=prev and
             self.w.ctypes.data==self.ptr,'illegal move')
        self.pos=None
        rc=self.lib.dense_move(self.w,self.f,prev,to,self.e,self.leaves,self.root)
        need(rc==0,('commit failed',rc))
        stamp=self.root.tobytes()
        if registry is not None:need(stamp==registry[to],'verification failed')
        self.pos=to
        return stamp

    def detail(self):
        return dict(payload=self.w.nbytes,factors=self.f.nbytes,descriptor=self.e.nbytes,external=0,
                    merkle=self.leaves.nbytes+self.root.nbytes,registration_tile=self.lib.bridge_preflight(),
                    row_steps=32,entry_exit_tile=self.lib.bridge_work(),flag_scratch=64,bounds_ns=self.proof_ns)


def products(obj,dll,folded,x):
    fun=dll.folded16 if folded else dll.grid16
    answer=[]
    for j in range(3):
        y=np.empty((len(x),2304),'<f4')
        need(fun(obj.w[j],obj.e[j],15 if folded else 16,x,len(x),2304,3072,y)==0,'dot')
        need(np.isfinite(y).all(),'finite')
        answer.append([digest(row).hex() for row in y])
    return answer


def run():
    lib,dot=bind()
    reg=load('expected.json')
    grid=load('../integer_bridge/grouped.json')['sites']
    f,files=live.packets()
    s=schedule()
    x=np.random.Generator(np.random.PCG64(112317)).standard_normal((2,3072)).astype('<f4')
    w=read()
    address=w.ctypes.data
    start=[reg[t]['source'] for t in SITES]
    need(owner.flat(w)==start,'source')
    result=dict(host=platform.machine(),team=lib.team(),width=lib.width_fast(),source=start,factors=files,
                path=[ALL[i] for i in s],inputs=digest(x).hex(),modes={})
    for name,folded in [('marked',True),('index',False)]:
        o=Fold(lib,w,f,reg) if folded else Grid(lib,w,f,1,grid)
        need(owner.flat(w)==start and w.ctypes.data==address,'preflight')
        registry={RAW:o.ref()}
        probes={}
        for i,state in enumerate([0]+s+[RAW]):
            stamp=o.change(state)
            need(stamp==o.ref()==registry.setdefault(state,stamp),'root')
            need(address==w.ctypes.data,'address')
            target=start if state==RAW else [reg[t]['raw' if folded else 'grid'][ALL[state]] for t in SITES]
            need(owner.flat(w)==target,'flat')
            if state!=RAW and ALL[state] not in probes:
                probes[ALL[state]]=products(o,dot,folded,x)
            if i%25==0:print(name,i,file=sys.stderr,flush=True)
        need(len(registry)==17 and len(probes)==16 and owner.flat(w)==start,'return')
        if not folded:need(not o.side.any(),'index cleared')
        result['modes'][name]=dict(steps=len(s),verified=len(s)+2,roots={k:v.hex() for k,v in registry.items()},
                                 final=owner.flat(w),products=probes,**o.detail())
        del o
    need(result['modes']['marked']['products']==result['modes']['index']['products'],'projection outputs')
    return result


if __name__=='__main__':
    need(sys.argv[1:]==['--stream'],'mode')
    print(json.dumps(run(),sort_keys=True,indent=1,allow_nan=False))
