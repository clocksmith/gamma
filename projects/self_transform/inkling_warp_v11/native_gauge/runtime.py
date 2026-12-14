"""Exclusive two-pass native writer. No persistent origin information in the state pins."""
from collections import Counter
import math,hashlib,time
import numpy as np
import native as core
from axes import capacity,require,validate,decoded,read_code,set_code,compile_rank
from audit import intervals

def encode_digits(R,K,m,d):
    dx=d.ravel()
    mx=m.ravel()
    for p in np.flatnonzero(mx>1):
        R+=K*int(dx[p])
        K*=int(mx[p])
    return R,K

def restore_digits(R,m,first):
    idx=first.ravel()
    counts=m.ravel()
    for pos in np.flatnonzero(counts>1):
        R,digit=divmod(R,int(counts[pos]))
        idx[pos]+=digit
    return R

def audit_site(w,f):
    """Original publication order, exact independent interval tests, one-time canonicalization."""
    validate(f)
    start=core.sha(w)
    before=core.sha(*f)
    ab=decoded(f)
    hist=Counter()
    subtraction=snapfail=changed=0
    h=hashlib.sha256()
    for sl in core.tiles(len(w)):
        v=w[sl]
        d=core.change(ab,sl)
        y,lo,m,digit,free,sub,snap=core.inspect(v,d,4)
        intervals(v,d,y,lo,m,digit,free)
        h.update(y)
        hist.update(m[m>1].tolist())
        subtraction+=int(np.count_nonzero(sub!=v))
        snapfail+=int(np.count_nonzero(snap!=v))
        changed+=int(np.count_nonzero(y!=v))
    del ab
    compile_rank(f)
    after=core.sha(*f)
    g=hashlib.sha256()
    canonical_counts=Counter()
    ab=decoded(f)
    for sl in core.tiles(len(w)):
        d=core.change(ab,sl)
        y,lo,m,digit,free=core.inspect(w[sl],d,0)
        canonical_counts.update(m[m>1].tolist())
        g.update(y)
    require(core.sha(w)==start,'audit changed weight')
    return dict(initial=start,publication=before,canonical=after,ordinary=h.hexdigest(),
                compiled=g.hexdigest(),counts_match=hist==canonical_counts,
                original_hist=sorted(hist.items()),hist=sorted(canonical_counts.items()),
                ordinary_changes=changed,miss_sub=subtraction,miss_snap=snapfail,
                dimensions=list(w.shape),rank=len(f[0]))

def stamp(sites):
    return [(core.sha(w),core.sha(*f)) for w,f in sites]

def ready(sites):
    # No recovery content in a pin. We do not consult observed ranks, multiplicities
    # or row addresses to decide an inverse.
    return stamp(sites)

def copies(f):
    return tuple(x.copy() for x in f)

def digits(sites,k):
    return [read_code(f,k) for w,f in sites]

def combine(sites,k,codes):
    N=0
    for i in reversed(range(len(sites))):
        cap=capacity(k,len(sites[i][1][0]))
        require(0<=codes[i]<cap,'overlarge digit')
        N=N*cap+codes[i]
    return N

def encode(sites,k,R,K):
    require(0<=R<K,'input rank')
    if k=='external':
        return [0]*len(sites),R.to_bytes(((K-1).bit_length()+7)//8,'little')
    v=[]
    room=1
    for w,f in sites:
        cap=capacity(k,len(f[0]))
        room*=cap
        R,a=divmod(R,cap)
        v.append(a)
    require(K<=room and not R,'whole-class capacity')
    return v,None

def propagate(sites,arm,codes,rank,undo,commit,expected):
    R=rank
    K=1
    for site,(w,f) in enumerate(sites):
        h=hashlib.sha256()
        if undo and arm!='external':
            copy=copies(f)
            set_code(copy,arm,codes[site],True)
            ab=decoded(copy)
            del copy
        else:ab=decoded(f)
        for sl in core.tiles(len(w)):
            d=core.change(ab,sl)
            y,lo,m,pos,free=core.inspect(w[sl],d,int(undo))
            if undo:
                require(np.array_equal(y,w[sl]),'not ordinary')
                R=restore_digits(R,m,lo)
                if arm=='external':K*=math.prod(m[m>1].tolist())
                v=core.ALPH[lo]
            else:
                R,K=encode_digits(R,K,m,pos)
                v=y
            h.update(v)
            if commit:w[sl]=v
            del d,y,lo,m,pos,free,v
        del ab
        require(h.hexdigest()==expected[site],'projection preflight' if not commit else 'changed during commit')
    return R,K

def test_factor(sites,k,code,undo):
    # The transient rank arrays exist for one projection at a time.
    result=[]
    count=0
    for (_,f),x in zip(sites,code,strict=True):
        shadow=copies(f)
        count+=set_code(shadow,k,x,undo)
        require(read_code(shadow,k)==(0 if undo else x),'factor inverse')
        if k in ('perm','turn'):
            for v,u in zip(f,shadow,strict=True):
                require(np.array_equal(np.sort(v.ravel()&32767),np.sort(u.ravel()&32767)),'magnitudes')
        reverse=copies(shadow)
        set_code(reverse,k,x,not undo)
        require(core.sha(*reverse)==core.sha(*f),'factor replay')
        result.append(core.sha(*shadow))
        del reverse,shadow
    return result,count

def write(sites,initial,target,arm,undo=False,side=None,expected_factor=None):
    t=time.perf_counter()
    require(arm in ('external','perm','turn','dyadic') and type(undo) is bool,'method')
    require((type(side) is bytes if arm=='external' and undo else side is None),'external input')
    require(len(sites)==len(initial)==len(target) and stamp(sites)==initial,'initial digest')
    for w,f in sites:
        validate(f)
        require(w.ndim==2 and w.dtype==np.uint16 and w.shape==(len(f[1]),f[0].shape[1]) and
                w.flags.c_contiguous and w.flags.writeable and not any(np.shares_memory(w,x) for x in f),'matrix')
    # Defend against two separately registered matrices or factors sharing storage.
    buffers=[v for w,f in sites for v in (w,*f)]
    bounds=sorted((v.ctypes.data,v.ctypes.data+v.nbytes) for v in buffers)
    require(all(a[1]<=b[0] for a,b in zip(bounds,bounds[1:])),'overlap')
    a=time.perf_counter()
    code=digits(sites,arm)
    require(undo or not any(code),'noncanonical entry')
    rank=int.from_bytes(side,'little') if side is not None else combine(sites,arm,code)
    R,K=propagate(sites,arm,code,rank,undo,False,target)
    if not undo:code,side=encode(sites,arm,R,K)
    else:require(not R and expected_factor is not None,'unconsumed or unpinned')
    if undo and arm=='external':
        require(len(side)==((K-1).bit_length()+7)//8,'external length')
    after,ops=test_factor(sites,arm,code,undo)
    if undo:require(after==expected_factor,'wrong restoration')
    b=time.perf_counter()
    require(propagate(sites,arm,code,rank,undo,True,target)==(R,K),'two passes disagree')
    c=time.perf_counter()
    for (_,f),x in zip(sites,code,strict=True):set_code(f,arm,x,undo)
    d=time.perf_counter()
    active=stamp(sites)
    require(active==list(zip(target,after,strict=True)),'final state')
    end=time.perf_counter()
    info=dict(pin_s=a-t,preflight_s=b-a,weights_s=c-b,factors_s=d-c,verification_s=end-d,
              elapsed_s=end-t,ops=ops,side_bytes=0 if side is None else len(side))
    return active,(None if undo else side),info
