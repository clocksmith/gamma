"""One registered owner per process. Numerical tests only, no model generations."""
import ctypes as c
import hashlib,json,os,platform,sys,resource
import numpy as np
from owner import (native,Owner,expected,live,flat,reference,read,check,tick,WORDS,HERE,ALL,SITES,SEG)
from race import one


def attach():
    api=native()
    api.alternative_work.argtypes=[]
    api.alternative_work.restype=c.c_size_t
    p,i=c.c_void_p,c.c_int
    api.extent.argtypes=[p,p,i,p]
    api.extent.restype=i
    api.transfer_extra.argtypes=[p,p,p,i,i,c.c_uint,p,p,p,p]
    api.transfer_extra.restype=i
    return api


def ptr(x):return x.ctypes.data if x is not None else None


class Alternative:
    """Only backed may hold a separate input and output. A failure ends the trial."""
    def __init__(self,api,x,f,method,anchors):
        self.api,self.f,self.anchors=api,f,anchors
        self.mode=method
        self.ready=False
        self.state=''
        self.x=x
        self.states={}
        self.registry={}
        self.saved=None
        self.dest=x
        self.cap=0
        self.a=self.b=None
        self.root=np.empty((4,32),'u1')
        self.leaves=np.empty((3,72,32),'u1')
        self.capacity={}
        start=tick()
        if method=='sparse':
            counts=np.empty(SEG,'<u4')
            for tag in ALL[1:]:
                rc=api.extent(ptr(x),ptr(f),live.tag(tag),ptr(counts))
                check(rc==0 and counts.max()<=3072*1152,'preflight')
                self.capacity[tag]=counts.tolist()
                self.cap=max(self.cap,max(self.capacity[tag]))
            self.a=np.zeros((SEG,1152+self.cap),'<u4')
            self.b=np.zeros_like(self.a)
        else:
            check(method in ('backed','backed-check'),'unknown method')
            self.saved=x
            x.setflags(write=False)
            self.dest=np.empty_like(x)
        self.preparation=tick()-start
        self.original=ptr(x)
        self.target=ptr(self.dest)
        self._enroll()

    def _enroll(self):
        check(flat(self.x)==self.anchors[''],'original words')
        # The checked API's argument type is mutable for historical reasons.
        # Take the digest of the immutable input with the independent implementation.
        self.states['']=reference(self.x,self.a)
        self.registry['']=dict(flat=self.anchors[''],hash=self.states[''].hex())
        for name in ALL[1:]:
            self._change(name,True)
            digest=self.root.tobytes()
            check(digest==reference(self.x,self.a) and flat(self.x)==self.anchors[name],'registration '+name)
            if self.a is not None:
                check(self.a[:,:1152].sum(1).tolist()==self.capacity[name],'extent')
            self.states[name]=digest
            self.registry[name]=dict(flat=self.anchors[name],hash=digest.hex())
            self._change('',True)
            check(flat(self.x)==self.anchors[''] and self.root.tobytes()==self.states[''],'reset '+name)
        self.ready=True

    def _change(self,tag,registering=False):
        old=self.state
        check(type(old) is str and tag!=old and tag in ALL and
              (registering or tag in self.states),'invalid edge')
        self.state=None
        if self.saved is not None and tag=='':
            self.x=self.saved
            if self.mode=='backed-check':
                # Parallel digest, just as for active sites.
                self.api.saved_fingerprint(ptr(self.x),0,None,ptr(self.leaves),ptr(self.root))
            else:
                self.root[:]=np.frombuffer(self.states[''],'u1').reshape(4,32)
        else:
            check(ptr(self.dest)==self.target and not self.f.flags.writeable,'unprotected')
            rc=self.api.transfer_extra(self.target,ptr(self.saved),ptr(self.f),live.tag(old),live.tag(tag),
                                       self.cap,ptr(self.a),ptr(self.b),ptr(self.leaves),ptr(self.root))
            check(rc==0,'native update '+str(rc))
            self.x=self.dest
            self.a,self.b=self.b,self.a
        check((registering and tag!='') or self.root.tobytes()==self.states[tag],'bad hash')
        check(ptr(self.x)==(self.target if tag else self.original),'changed array')
        self.state=tag

    def move(self,tag,audit):
        check(self.ready and not audit,'mode')
        self._change(tag)
        return 0

    def close(self):
        check(self.state=='' and flat(self.x)==self.anchors[''] and
              reference(self.x,self.a)==self.states[''],'end')
        if self.a is not None:check(not self.a.any() and not self.b.any(),'retained state')
        self.ready=False


def run(method,clock):
    api=attach()
    check(method in ('embedded','index','sparse','backed','backed-check'),'arm')
    # Separate name for the read-only signature. Reuse the original code.
    api.saved_fingerprint=api['fingerprint']
    api.saved_fingerprint.argtypes=[c.c_void_p,c.c_int,c.c_void_p,c.c_void_p,c.c_void_p]
    api.saved_fingerprint.restype=None
    cpu=clock!='mac'
    check((api.team(),api.width_fast())==((6,512) if cpu else (1,0)),'CPU')
    start=tick()
    f,digests=live.packets()
    anchors=expected()[int(method!='embedded')]
    path=read(HERE/'../narrow_merge/schedule.json') if cpu else ['H','HC','HCV','CV','CD','HCVD','D','']
    x=np.empty(WORDS,'<u2')
    load=tick()
    check(sys.stdin.buffer.readinto(x)==x.nbytes and not sys.stdin.buffer.read(1),'source stream')
    ready=tick()
    check(flat(x)==anchors[''],'BF16 identity')
    create=tick()
    if method in ('index','embedded'):
        owner=Owner(api,x,f,int(method=='index'),anchors)
        mem=dict(capacity=0,spare=0,bytes_per_thread=api.fast_bytes(),proof=api.reference_bytes(),bounds={})
    else:
        owner=Alternative(api,x,f,method,anchors)
        mem=dict(capacity=owner.cap,spare=x.nbytes if owner.saved is not None else 0,
                 bytes_per_thread=api.alternative_work(),proof=api.alternative_work(),
                 bounds=owner.capacity,preflight_ns=owner.preparation)
    enrolled=tick()
    mem.update(stream_bytes=0 if owner.a is None else owner.a.nbytes*2,
               digest_bytes=sum(map(len,owner.states.values())),leaf_bytes=owner.leaves.nbytes,
               root_bytes=owner.root.nbytes,margin_bytes=owner.margins.nbytes if hasattr(owner,'margins') else 0,
               factors=f.nbytes,live=x.nbytes,library=os.stat(os.environ['LIB_FAST']).st_size)
    rec=one(owner,path,False,clock)
    owner.close()
    check(ptr(owner.x)==ptr(x),'pointer')
    return dict(method=method,arch=platform.machine(),threads=api.team(),width=api.width_fast(),packets=digests,
                registry=owner.registry,run=rec,returned=flat(x),elapsed_ns=tick()-start,memory=mem,
                source_ns=ready-load,registration_ns=enrolled-create,prepare_ns=load-start,
                peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1024 if cpu else 1))


if __name__=='__main__':
    check(len(sys.argv)==3 and sys.argv[2] in ('mac','first','second','verify'),'command')
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(',',':'),allow_nan=False))
