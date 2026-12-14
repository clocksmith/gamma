"""Dense-plane packet. Every power of two and orientation is fixed before application."""
import ctypes as ct,hashlib,os,struct,time
from contextlib import contextmanager
import numpy as np
import budget_map as bm
import fit_budget as ft
from measure import expanded_header
H,W,K,L=2304,3072,16,192
SHORT=21760
LONG=25792
AXIS=struct.Struct('<4sHBB24s')
KINDS={'plane':b'DP01','fixed':b'FX01','direct':b'BC01','wide':b'WX01'}
C=ct.CDLL(os.environ['PLANE_LIB']).pturn
C.restype=ct.c_int
C.argtypes=[ct.c_int,ct.c_void_p,ct.c_void_p,ct.c_void_p,ct.c_int,ct.c_int,ct.c_int]

def check(a,m):
    if not a:raise ValueError(m)
def hashit(*args):
    h=hashlib.sha256()
    for x in args:h.update(x)
    return h.digest()
def parts(n=H):
    for i in range(0,n,64):yield slice(i,min(n,i+64))
def header(site,root):
    check(site in range(4,24) and type(root) is bytes and len(root)==32,'axis binding')
    return AXIS.pack(b'AX01',site,K,L,root[:24])
def choose(q,root,site):
    check(q.dtype==np.int16 and q.shape==(H,W) and np.abs(q.astype('i4')).max()<=16384,'start')
    groups=q.reshape(H,K,L)
    live=groups.max(axis=2)
    check(live.min()>0,'empty positive group')
    p=np.empty((H,K+1),dtype='u1')
    p[:,:K]=np.argmax(groups,axis=2)
    p[:,K]=np.clip((live.sum(1)+64*K)//(128*K),1,128)
    body=header(site,root)+p.tobytes()
    return body+hashit(root,body)
def expand(axis,root,site):
    check(type(axis) is bytes and len(axis)==39232 and axis[:32]==header(site,root)
          and axis[-32:]==hashit(root,axis[:-32]),'axis identity')
    a=np.frombuffer(axis[32:-32],dtype='u1').reshape(H,K+1)
    check(a[:,:K].max()<L and a[:,K].min()>=1 and a[:,K].max()<=128,'axis range')
    return a
def make_packet(bc,axis,kind,root):
    check(kind in KINDS and type(bc) is bytes and bc[:4]==KINDS['direct']
          and len(bc)==(LONG if kind=='wide' else SHORT) and
          bc[-32:]==hashit(b'BC01/v1',root,bc[:-32]),'field version')
    if kind=='direct':return bc
    src=KINDS[kind]+bc[4:-32]
    return src+hashit(b'DP01/v1',root,b'' if kind=='wide' else axis,src)

@contextmanager
def width(wide=False):
    # Standard BC01 solver, same numerical path. Only the storage and allocation caps can change.
    old_size,old_header,old_alloc=bm.SIZE,bm.header,ft.allocate
    try:
        bm.header=expanded_header
        if wide:
            bm.SIZE=LONG
            ft.allocate=lambda g:old_alloc(g,38)
        yield
    finally:
        bm.SIZE,bm.header,ft.allocate=old_size,old_header,old_alloc

def restore_field(pkt,site,root,axis,kind):
    check(kind in KINDS and type(pkt) is bytes and pkt[:4]==KINDS[kind] and
          len(pkt)==(LONG if kind=='wide' else SHORT),'packet')
    src=b'BC01'+pkt[4:-32]
    ordinary=src+hashit(b'BC01/v1',root,src)
    check(make_packet(ordinary,axis,kind,root)==pkt,'packet integrity')
    with width(kind=='wide'):a,b,angles,live=bm.decode(ordinary,site,root.hex())
    check(not live,'unexpected auxiliary live turn')
    if angles.any():b=ft.rotate(b,-angles)
    return a,b

def field(ab,s,sl):
    a,b=ab
    d=(a[sl]@b)/s[sl]
    check(d.shape==(sl.stop-sl.start,W) and np.isfinite(d).all() and np.abs(d).max()<65535.5,'displacement range')
    return np.ascontiguousarray(bm.nint(d))

def apply(q,d,p,fixed,direction,commit):
    n=len(q)
    check(direction in (-1,1) and type(commit) is bool and type(fixed) is bool and
          q.shape==d.shape==(n,W) and p.shape==(n,K+1) and q.dtype==np.int16 and
          d.dtype==np.int32 and p.dtype==np.uint8 and q.flags.writeable and
          all(a.flags.c_contiguous and a.flags.aligned for a in (q,d,p))
          and not any(np.shares_memory(q,x) for x in (p,d)),'plane layout')
    status=C(n,q.ctypes.data,d.ctypes.data,p.ctypes.data,int(fixed),direction,int(commit))
    check(status>=0,'invalid coefficient')
    return status

def move(q,s,site,root,previous,axis,kind,payload,direction,source=None):
    begin=time.perf_counter()
    check(direction in (1,-1) and q.shape==(H,W) and q.dtype==np.int16 and q.flags.writeable and
          s.dtype==np.float32 and s.shape==(H,1) and (s>0).all() and np.isfinite(s).all()
          and not np.shares_memory(q,s) and q.flags.c_contiguous and s.flags.c_contiguous,'weight layout')
    check(hashit(q,s)==previous,'wrong state')
    p=None if kind in ('wide','direct') else expand(axis,root,site)
    if kind=='full':
        check(payload is None and source is not None and source[0].dtype==source[1].dtype==np.float64
              and not any(v.flags.writeable or np.shares_memory(v,q) for v in source)
              and source[0].shape[0]==H and source[1].shape==(source[0].shape[1],W),'mutable source')
        ab=source
    else:
        check(source is None,'unexpected full factors')
        ab=restore_field(payload,site,root,axis,kind)
    decoded=time.perf_counter()
    bad=None
    for commit in (False,True):
        for sl in parts():
            d=field(ab,s,sl)
            if kind in ('direct','wide'):
                t=q[sl].astype('i4')+direction*d
                rejected=((t>32767)|(t< -32768)).any(axis=1)
                fault=int(rejected.argmax()+1) if rejected.any() else 0
                if not fault and commit:q[sl]=t
            else:fault=apply(q[sl],d,p[sl],kind=='fixed',direction,commit)
            if fault:
                check(not commit and direction==1,'preflight inconsistency')
                bad=sl.start+fault-1
                break
        if not commit:ready=time.perf_counter()
        if bad is not None:break
    wrote=time.perf_counter()
    current=hashit(q,s)
    if bad is not None:check(current==previous,'rejection changed bytes')
    return current,dict(sha=current.hex(),rejected=bad,prior_and_decode_s=decoded-begin,
          preflight_s=ready-decoded,commit_s=wrote-ready,verify_s=time.perf_counter()-wrote,
          seconds=time.perf_counter()-begin,factor_bytes=sum(v.nbytes for v in ab))
