"""FQ01. Only the selected words change their interpretation. Caller has exclusive access."""
import hashlib
import itertools
import struct
import time

import numpy as np

K,D=64,2304
IDS=tuple(range(32,58))+tuple(range(64,90))+tuple(range(15,25))+(10,14)
LOCAL=tuple(range(K))
HEADER=struct.Struct('<4sHHHHHH16s')
CENTER,STEP,SHIFT=30720,8192,17


def vocabulary():
    out=[[0]*8]
    for i,j in itertools.combinations(range(8),2):
        for a,b in itertools.product((-2,2),repeat=2):
            q=[0]*8
            q[i],q[j]=a,b
            out.append(q)
    out.extend(z for z in itertools.product((-1,1),repeat=8) if sum(v<0 for v in z)%2==0)
    bank=np.asarray(out,dtype=np.int32)
    bank.flags.writeable=False
    return bank


BANK=vocabulary()


def fold(words):
    x=words.astype(np.int32)
    return ((2*(x&32767)+(x>>15)-CENTER+32768)&65535)-32768


def unfold(z):
    x=(z+CENTER)&65535
    return ((x>>1)+((x&1)<<15)).astype('<u2')


def metadata(root):
    if len(root)!=64:
        raise ValueError('wrong digest length')
    pin=hashlib.sha256(b'inkling-lm-head'+bytes(IDS)+bytes.fromhex(root)).digest()
    return HEADER.pack(b'FQ01',K,D,CENTER,STEP,SHIFT,len(BANK),pin[:16])


def encode(root,indices):
    if (indices.shape!=(K,D//8) or indices.dtype!=np.uint8 or
            np.max(indices)>=len(BANK)):
        raise ValueError('invalid code assignment')
    raw=indices.tobytes()
    m=metadata(root)
    return m+hashlib.sha256(m+raw).digest()+raw


def decode(root,packet):
    if not isinstance(packet,bytes) or len(packet)!=64+K*D//8:
        raise ValueError('bad length')
    if (packet[:32]!=metadata(root) or
            hashlib.sha256(packet[:32]+packet[64:]).digest()!=packet[32:64]):
        raise ValueError('bad packet')
    v=np.frombuffer(packet,dtype='u1',offset=64).reshape(K,D//8)
    if np.max(v)>=len(BANK):
        raise ValueError('unknown code vector')
    return v


def digest(words,rows=LOCAL):
    h=hashlib.sha256()
    for r in rows:
        h.update(words[r])
    return h.hexdigest()


def supported(x):
    return x.min()>=-32768 and x.max()<=32767


def row_change(word,coeff,inv):
    v=BANK[coeff].reshape(-1)*STEP
    if inv:
        z=word.view('<i2').astype(np.int32)-v
        if not supported(z):
            raise OverflowError('inverse')
        y=unfold(z)
        if (y&32767).max()>=32640:
            raise ValueError('nonfinite restored weights')
        return y
    if (word&32767).max()>=32640:
        raise ValueError('nonfinite starting weights')
    z=fold(word)+v
    if not supported(z):
        raise OverflowError('forward')
    return z.astype('<i2').view('<u2')


def change(words,root,packet,before,undo=False,rows=LOCAL):
    """Check all 64 rows before altering even one. No reference values on undo."""
    start=time.perf_counter_ns()
    if (not isinstance(words,np.ndarray) or words.dtype!=np.dtype('<u2') or
            not words.flags.c_contiguous or not words.flags.writeable or
            rows not in (LOCAL,IDS) or words.shape!=((K if rows==LOCAL else 200058),D)
            or type(undo)!=bool):
        raise ValueError('unsupported storage')
    if (not undo and root!=before) or digest(words,rows)!=before:
        raise ValueError('unexpected state')
    codes=decode(root,packet)
    h=hashlib.sha256()
    for k,r in enumerate(rows):
        h.update(row_change(words[r],codes[k],undo))
    expected=h.hexdigest()
    if undo and expected!=root:
        raise ValueError('wrong inverse')
    pre=time.perf_counter_ns()
    for k,r in enumerate(rows):
        words[r]=row_change(words[r],codes[k],undo)
    written=time.perf_counter_ns()
    actual=digest(words,rows)
    if actual!=expected:
        raise RuntimeError('reject process, write mismatch')
    stop=time.perf_counter_ns()
    return dict(undo=undo,sha=actual,preflight_ns=pre-start,write_ns=written-pre,
                verify_ns=stop-written,total_ns=stop-start)
