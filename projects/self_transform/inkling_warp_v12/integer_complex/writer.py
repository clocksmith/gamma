"""One trusted synchronous owner with a content-locked three-packet menu."""
from __future__ import annotations
import ctypes as c
import hashlib,json,os,platform,sys,time
from pathlib import Path
import numpy as np
import group_ops as gs
import holder

HERE=Path(__file__).resolve().parent
STATES=('','A','B','AB','C','AC','BC','ABC')
SEQ=(1,3,7,6,4,5,2,7,1,0)
NAMES=('sibling','cross','real')
RAW=-1
TAGS={1:'side',2:'inside'}
now=time.perf_counter_ns
need=holder.need
digest=holder.digest
LEAVES=holder.LEAVES
flat=holder.owner.flat


def native():
    lib=c.PyDLL(os.environ['MAP_LIB'])
    def arr(t,shape,write=False):
        return np.ctypeslib.ndpointer(dtype=t,shape=shape,flags='C_CONTIGUOUS,ALIGNED'+(',WRITEABLE' if write else ''))
    i=c.c_int
    w=arr('<u2',holder.owner.WORDS,True)
    e=(3,2304)
    menu=arr('i1',(3,4092))
    sn=(3,3,192)
    for name in ['phase_scratch','phase_temp','phase_lanes','team']:
        fn=getattr(lib,name)
        fn.argtypes=[]
        fn.restype=c.c_size_t if name in ('phase_scratch','phase_temp') else i
    lib.phase_check.argtypes=[w,i,arr('i1',e,True),arr('<u4',(LEAVES,3),True),menu,arr('<i2',sn,True)]
    lib.phase_check.restype=i
    lib.phase_change.argtypes=[w,menu,arr('<i2',sn),i,i,i,arr('i1',e),c.c_void_p,c.c_void_p,
                              c.c_uint32,arr('u1',(3,72,32),True),arr('u1',(4,32),True)]
    lib.phase_change.restype=i
    if hasattr(lib,'phase_test_row'):
        lib.phase_test_row.argtypes=[arr('<u2',(3072,),True),i,i,i,menu,i,i]
        lib.phase_test_row.restype=i
    return lib


def packets():
    return tuple((HERE/'../generation/functions-run'/(name+'.bin')).read_bytes() for name in NAMES)


def authorize(raw,expected):
    need(type(raw)==tuple and len(raw)==3,'three packets')
    for k,z in zip('ABC',raw):
        ops=gs.decode(z)
        need(digest(z).hex()==expected[k],'unknown packet')
        need(all(s.shift==2 and s.mode in (3,4) for s in ops),'phase parameters')
    return np.frombuffer(b''.join(raw),dtype='i1').reshape(3,4092)


def targets(report,mode):
    source=report['sites']
    sets=[source[k] for k in holder.SITES]
    flat_ids={RAW:[s['source'] for s in sets]}
    roots={}
    for idx,name in enumerate(STATES):
        r=[s['results'][TAGS[mode]][name] for s in sets]
        flat_ids[idx]=[site['flat'] for site in r]
        roots[idx]=b''.join(bytes.fromhex(site['tree']) for site in r)
    return flat_ids,roots


class Owner:
    """No concurrent or re-entrant use. Error after commit poisons this instance."""
    def __init__(self,api,w,mode,report):
        need(mode in TAGS and w.flags.owndata and w.flags.c_contiguous,'ownership')
        self.w,self.api,self.mode=w,api,mode
        self.ptr=w.ctypes.data
        self.pos=None
        self.side=self.offset=None
        self.flat_ids,ids=targets(report,mode)
        start=now()
        self.menu=authorize(packets(),report['packets'])
        self.sine=np.empty((3,3,192),'<i2')
        self.e=np.empty((3,2304),'i1')
        ledger=np.empty((LEAVES,3),'<u4')
        need(flat(w)==self.flat_ids[RAW],'checkpoint')
        root=holder.owner.reference(w,None)[:96]
        self.prepare_ns=now()-start
        start=now()
        status=api.phase_check(w,mode,self.e,ledger,self.menu,self.sine)
        need(status==0,('registration refused',status))
        self.prove_ns=now()-start
        self.e.setflags(write=False)
        self.sine.setflags(write=False)
        need(all(digest(self.e[i]).hex()==report['sites'][k]['exponents'] for i,k in enumerate(holder.SITES)),'row scale')
        need(flat(w)==self.flat_ids[RAW],'registration changed source')
        self.count=0
        if mode==1:
            self.offset=np.r_[0,np.cumsum((ledger[:,1]+7)//8)].astype('<u4')
            self.offset.setflags(write=False)
            self.count=int(self.offset[-1])
            self.side=np.zeros(self.count,'u1')
        else:need((ledger[:,0]>=ledger[:,1]).all(),'carrier count')
        self.leaves=np.empty((3,72,32),'u1')
        self.root=np.empty((4,32),'u1')
        self.args=(self.e,self.side.ctypes.data if self.count else None,
                        self.offset.ctypes.data if self.count else None,self.count,self.leaves,self.root)
        self.refs={RAW:root+self.aux()}
        self.ids=ids
        self.pos=RAW

    def aux(self):
        value=digest(self.e)
        if self.side is not None:value=digest(value+digest(self.offset)+digest(self.side))
        return value

    def check(self):
        need(self.pos is not None,'poisoned')
        need(flat(self.w)==self.flat_ids[self.pos],'flat target')
        need(holder.owner.reference(self.w,None)[:96]+self.aux()==self.refs[self.pos],'tree target')
        if self.pos==RAW and self.count:need(not self.side.any(),'stale index')

    def move(self,target):
        pos=self.pos
        need(pos is not None and type(target) is int and RAW<=target<=7 and target!=pos
             and self.ptr==self.w.ctypes.data,'move refused')
        self.pos=None
        ok=self.api.phase_change(self.w,self.menu,self.sine,self.mode,pos,target,*self.args)
        need(ok==0,('commit failed',ok))
        got=self.root.tobytes()
        if pos==RAW:
            # Side data are verified separately against a Python digest on
            # first entry. They stay invariant on every subsequent move.
            aux=self.aux()
            for k,v in self.ids.items():self.refs[k]=v+aux
        need(got==self.refs[target],'unexpected destination')
        self.pos=target
        return got

    def bytes(self):
        return dict(live=self.w.nbytes,packets=self.menu.nbytes,coefficients=self.sine.nbytes,
                    exponents=self.e.nbytes,external=self.count,offsets=0 if not self.count else self.offset.nbytes,
                    merkle=self.leaves.nbytes+self.root.nbytes,references=sum(map(len,self.refs.values())),
                    registration_worker=self.api.phase_scratch(),serving_worker=self.api.phase_temp(),
                    sine_table=4096,ledger=LEAVES*3*4)


def run(timed):
    need(sys.byteorder=='little','byte order')
    report=holder.load(HERE/'destinations.json')
    api=native()
    need(not hasattr(api,'phase_test_row'),'live build')
    w=holder.read()
    details=dict(host=platform.machine(),team=api.team(),lanes=api.phase_lanes(),timed=timed,
                 packets=report['packets'],source=flat(w),runs=[])
    for mode in ((2,1,1,2) if timed else (2,1)):
        start=now()
        live=Owner(api,w,mode,report)
        register=now()-start
        changes=[]
        for i,target in enumerate([0]+list(SEQ)*10+[RAW]):
            start=now()
            result=live.move(target)
            duration=now()-start
            if not timed or i in (0,101):live.check()
            changes.append([target,duration,result.hex()])
            if i%25==0:print(TAGS[mode],i,file=sys.stderr,flush=True)
        need(details['source']==flat(w),'failed recovery')
        details['runs'].append(dict(mode=TAGS[mode],registration_ns=register,proof_ns=live.prove_ns,
                                    startup_ns=live.prepare_ns,bytes=live.bytes(),moves=changes,
                                    exit=flat(w)))
        del live
    return details


if __name__=='__main__':
    need(len(sys.argv)==2 and sys.argv[1] in ('--check','--clock'),'mode')
    print(json.dumps(run(sys.argv[1]=='--clock'),sort_keys=True,indent=1,allow_nan=False))
