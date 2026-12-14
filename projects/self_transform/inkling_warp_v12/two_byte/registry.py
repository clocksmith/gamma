"""Register complete finite images from a single, initially unmodified BF16 allocation."""
import ctypes as c
from pathlib import Path
import os,sys,json,time,hashlib
import numpy as np
from product import H,W,SITES,verify,require,sha

now=time.perf_counter_ns
HERE=Path(__file__).resolve().parent
LETTERS='HMPT'
SEG=6
SLOT=16392
ROOTS=json.loads((HERE/'../narrow_merge/direct.json').read_bytes())['roots']


def flat(values):return [sha(q) for q in values]


def tree(weights,side):
    """Independent Python tree for registration only, after the C work."""
    roots=[]
    for x in weights:
        leaves=b''.join(hashlib.sha256(memoryview(x[j:j+32]).cast('B')).digest() for j in range(0,H,32))
        roots.append(hashlib.sha256(leaves).digest())
    roots.append(hashlib.sha256(memoryview(side).cast('B')).digest() if side is not None else bytes(32))
    return b''.join(roots)


def name(mask):return ''.join(q for i,q in enumerate(LETTERS) if mask>>i&1)


def index(key):
    mask=sum(1<<LETTERS.index(q) for q in key)
    require(0<=mask<16 and name(mask)==key,'mask')
    return mask


def path():
    original=json.loads((HERE/'../narrow_merge/schedule.json').read_bytes())
    p=[tag.translate(str.maketrans('HCVD',LETTERS)) for tag in original]
    require(len(p)==100 and p[-1]=='' and set(map(index,p))==set(range(16)),'schedule')
    return p


def reader():
    lib=c.PyDLL(os.environ['REGISTER_LIB'])
    for nm in ('fast_bytes','reference_bytes','slices_bytes','team','width_fast','lane_limit'):
        fn=getattr(lib,nm)
        fn.argtypes=[]
        fn.restype=c.c_size_t if nm.endswith('bytes') else c.c_int
    require(lib.slices_bytes()==SEG*SLOT and lib.lane_limit()==512,'capacity')
    def arr(d,shape,mutable=True):
        return np.ctypeslib.ndpointer(dtype=d,shape=shape,flags='C_CONTIGUOUS,ALIGNED'+(',WRITEABLE' if mutable else ''))
    weights=arr('<u2',(3,H,W))
    factors=arr('<f4',(4,3,(H+W)*4),False)
    leaves=arr('u1',(3,H//32,32))
    root=arr('u1',(4,32))
    i,p=c.c_int,c.c_void_p
    lib.registration.argtypes=[weights,factors,i,i,p,leaves,root,arr('<u4',(SEG,))]
    lib.registration.restype=i
    lib.fingerprint.argtypes=[weights,i,p,leaves,root]
    lib.fingerprint.restype=None
    lib.transfer_checked.argtypes=[weights,factors,i,i,i,p,p,leaves,root]
    lib.transfer_checked.restype=i
    lib.missed.argtypes=[weights,factors,i]
    lib.missed.restype=c.c_uint64
    return lib


def ptr(x):
    if x is None:return None
    verify(x,'u1',(SEG,SLOT))
    require(x.flags.writeable and x.ctypes.data%8==0,'stream')
    return x.ctypes.data


def lengths(side):
    if side is None:return [0]*SEG
    return [int.from_bytes(row[:8].tobytes(),'little') for row in side]


class Registered:
    """Each instance borrows the one live array. Switch between owners only at rest."""
    def __init__(self,api,x,f,mode):
        verify(x,'<u2',(3,H,W))
        verify(f,'<f4',(4,3,21504))
        require(mode in ('index','embedded') and x.flags.owndata and x.flags.writeable and
                not f.flags.writeable and np.isfinite(f).all(),'configuration')
        self.api,self.x,self.f,self.mode=api,x,f,mode
        self.side=int(mode=='index')
        self.address=x.ctypes.data
        self.leaves=np.empty((3,H//32,32),'u1')
        self.root=np.empty((4,32),'u1')
        self.margin=np.empty(SEG,'<u4')
        self.a=np.zeros((SEG,SLOT),'u1') if self.side else None
        self.b=np.zeros_like(self.a) if self.side else None
        self.state=''
        self.ready=False
        self.expected={}
        self.registered={}

    def fingerprint(self):
        self.api.fingerprint(self.x,self.side,ptr(self.a),self.leaves,self.root)
        return self.root.tobytes()

    def preflight(self):
        """Refuse any unsupported destination without writing any weight."""
        start=now()
        require(not self.expected and self.state=='','already registered')
        initial=flat(self.x)
        require(initial==[ROOTS[str(k)] for k in SITES],'initial bytes')
        root=self.fingerprint()
        require(root==tree(self.x,self.a),'base tree')
        self.expected['']=root
        self.registered['']=dict(root=root.hex(),flat=initial,bits=[0]*SEG)
        for mask in range(1,16):
            tag=name(mask)
            before=now()
            error=self.api.registration(self.x,self.f,self.side,mask,ptr(self.b),self.leaves,self.root,self.margin)
            require(error==0 and self.margin.min()>=W-512,'preflight '+str((self.mode,tag,error)))
            self.expected[tag]=self.root.tobytes()
            n=lengths(self.b)
            require(max(n)<=8*(SLOT-8),'side capacity')
            self.registered[tag]=dict(root=self.expected[tag].hex(),margin=self.margin.tolist(),
                                      bits=n,proof_ns=now()-before)
            if self.side:self.b.fill(0)
        require(self.fingerprint()==root and flat(self.x)==initial,'preflight wrote bytes')
        self.proof_ns=now()-start

    def rehearse(self):
        require(not self.ready and len(self.expected)==16 and self.state=='','order')
        begin=now()
        for mask in range(1,16):
            tag=name(mask)
            self._move(tag)
            record=self.registered[tag]
            require(tree(self.x,self.a)==self.expected[tag] and lengths(self.a)==record['bits'],'foreign hash '+tag)
            record['flat']=flat(self.x)
            self._move('')
            require(flat(self.x)==self.registered['']['flat'],'failed return')
        self.rehearse_ns=now()-begin
        self.ready=True

    def _move(self,dest):
        start=now()
        src=self.state
        require(type(src)==str and src!=dest and dest in self.expected and
                self.x.ctypes.data==self.address and not self.f.flags.writeable,'ownership')
        self.state=None
        err=self.api.transfer_checked(self.x,self.f,index(src),index(dest),self.side,
                                      ptr(self.a),ptr(self.b),self.leaves,self.root)
        digest=self.root.tobytes()
        require(err==0 and digest==self.expected[dest] and self.x.ctypes.data==self.address,
                'fatal commit failure '+str((src,dest,err)))
        self.a,self.b=self.b,self.a
        self.state=dest
        return dict(ns=now()-start,source=src,destination=dest,hash=digest.hex())

    def switch(self,dest):
        require(self.ready,'owner')
        return self._move(dest)

    def close(self):
        require(self.state=='' and self.fingerprint()==self.expected[''] and
                flat(self.x)==self.registered['']['flat'],'closure')
        if self.side:require(not self.a.any() and not self.b.any(),'stale index')
        self.ready=False

    def report(self):
        return dict(images=self.registered,mode=self.mode,proof_ns=self.proof_ns,rehearse_ns=self.rehearse_ns,
              peak_used_bits=max(sum(v['bits']) for v in self.registered.values()),
              index_reserved=self.side*SEG*SLOT*2,registry_digests=sum(map(len,self.expected.values())),
              leaf_bytes=self.leaves.nbytes,root_bytes=self.root.nbytes,margin_bytes=self.margin.nbytes,
              scratch_per_thread=self.api.fast_bytes(),registration_per_thread=self.api.reference_bytes())


def load_both(words,f):
    core=reader()
    states={arm:Registered(core,words,f,arm) for arm in ('embedded','index')}
    for item in states.values():item.preflight()
    for item in states.values():item.rehearse()
    plain={name(i):core.missed(words,f,i) for i in range(1,16)}
    require(max(plain.values())<=words.size,'nearest')
    return states,dict(index=states['index'].report(),embedded=states['embedded'].report(),
                       nearest_bf16_misses=plain,threads=core.team(),vector_bits=core.width_fast(),
                       words=words.size,stored=words.nbytes,adapter_bytes=f.nbytes)


def timeline(holder):
    require(holder.state=='','stream start')
    clock=[]
    for item in path():
        start=now()
        event=holder.switch(item)
        event['wall_ns']=now()-start
        clock.append(event)
    require(holder.state=='' and holder.fingerprint()==holder.expected[''],'stream finish')
    return clock
