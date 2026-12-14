"""Decode pinned packets to their native ranks and views of the fixed-width merger."""
from pathlib import Path
import hashlib,struct
import numpy as np
from product import H,W,SITES,require,sha
from registry import LETTERS

Q2='b07fdff321f49c0f57535dcc41b36c04871eb1aa453e4902aeec0f5a6250f357'
PIN=bytes.fromhex('ddc09c8c476cdecd')
STRIDE=4*(H+W)


def decode_small(raw):
    require(len(raw)==4092 and raw[:16]==b'Q212'+bytes([1,1,3,0])+PIN and
            hashlib.sha256(raw[:-32]).digest()==raw[-32:] and
            hashlib.sha256(raw).hexdigest()==Q2,'wrong two-bit file')
    n=16
    out={}
    for site in SITES:
        weights=[]
        for width,shape in [(W,(1,W)),(H,(H,1))]:
            size=width//4
            scale=np.float32(struct.unpack_from('<e',raw,n)[0])
            n+=2
            require(0<scale and np.isfinite(scale),'scale')
            words=np.frombuffer(raw,'u1',count=size,offset=n)
            classes=(words[:,None]>>np.arange(0,8,2,dtype='u1'))&3
            w=np.array([-1.,-3.,1.,3.],dtype='<f4')[classes]*scale
            weights.append(w.reshape(shape))
            n+=size
        out[site]=tuple(weights)
    require(n+32==len(raw),'length')
    return out


def pad(f,h):
    f.fill(0)
    for pos,site in enumerate(SITES):
        a=f[pos,:4*W].reshape(4,W)
        b=f[pos,4*W:].reshape(H,4)
        x,y=h[site]
        a[0]=x[0]
        b[:,0]=y[:,0]
        # Check every product in short tiles, never a persistent dense delta.
        for r in range(0,H,16):
            target=x*y[r:r+16]
            actual=np.zeros_like(target)
            for k in range(4):actual+=b[r:r+16,k:k+1]*a[k]
            require(sha(target)==sha(actual),'zero padding')


def decode_dense(raw,magic=b'RA12'):
    require(magic in (b'RA12',b'LR12') and len(raw)==258096 and
            raw[:16]==magic+bytes([1,4,0,0])+PIN and
            hashlib.sha256(raw[:-32]).digest()==raw[-32:],'wrong rank-four file')
    values=np.frombuffer(raw,'<f4',count=3*STRIDE,offset=16).reshape(3,STRIDE)
    require(np.isfinite(values).all(),'non-finite')
    return values


def unpack(records,legacy=False):
    keys=LETTERS
    f=np.empty((4,3,STRIDE),'<f4')
    blocks={}
    names={}
    extra=0
    for j,k in enumerate(keys):
        file,expected=records[k]
        raw=Path(file).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==expected,'packet digest')
        if k=='H' and raw[:4]==b'Q212':
            h=decode_small(raw)
            pad(f[j],h)
            blocks[k]=h
            extra=sum(v.nbytes for pair in h.values() for v in pair)
        else:
            require(k!='H' or legacy,'wrong first packet')
            f[j]=decode_dense(raw,b'LR12' if legacy else b'RA12')
            blocks[k]={s:(f[j,i,:4*W].reshape(4,W),f[j,i,4*W:].reshape(H,4)) for i,s in enumerate(SITES)}
        names[k]=dict(bytes=len(raw),sha=expected,decoded=sha(f[j]))
        del raw
    f.setflags(write=False)
    for p in blocks.values():
        for pair in p.values():
            for v in pair:v.setflags(write=False)
    return f,blocks,dict(files=names,packed=sum(v['bytes'] for v in names.values()),
                     padded=f.nbytes,extra_rank_one=extra,joint_process=f.nbytes+extra,
                     unmerged=sum(w.nbytes for p in blocks.values() for pair in p.values() for w in pair),
                     digest=sha(f))
