"""Shared encoder inputs. Everything needed for an update is in the decoded stream."""
import json,sys
from pathlib import Path
import numpy as np
import library
from provider import provisioned,label
import fourth
from coords import I, P, lib, coord, require, words, digest, tiles, LIMIT

VOLUME=644087808
COUNT=4080
SITES=list(fourth.SHAPES)
INDEX={k:i for i,k in enumerate(SITES)}
OLD=49893544
lib.group_addresses.argtypes=[I,P,P,I,P]


def read(s):
    return json.loads(Path(s).read_bytes())


def registry():
    proof=read('../phase_fourth/fourth.json')
    require(proof['pass_size'] and proof['words']==VOLUME and proof['strips']==COUNT and
            OLD+proof['adapter']['framed']==proof['total']<=LIMIT,'eligibility')
    old=read('../native_gauge/measured/projections.json')
    byname={a['key']:a for a in old+proof['projections']}
    rows=[byname[label(k)] for k in SITES]
    require(len(byname)==len(rows)==144 and all(tuple(r['dimensions'])==fourth.SHAPES[k]
            for r,k in zip(rows,SITES)),'site count')
    return rows


def stream():
    x,_=library.pack_releases()
    y=fourth.encode_same()
    require(len(x)==OLD and len(x)+len(y)==read('../phase_fourth/fourth.json')['total'],'canonical length')
    return x+y


def decode(b):
    arrays,hashes=library.parse(b[:OLD])
    old=[{INDEX[library.KEYS[i]]:v for i,v in group.items()} for group in arrays]
    v=read('../phase_fourth/fourth.json')['adapter']
    require(digest(b[OLD:]).hex()==v['body_sha'],'frame')
    raw=fourth.unpack(b[OLD:])
    require(digest(raw).hex()==v['input_sha'],'fourth hash')
    full=np.frombuffer(raw,'<f4')
    require(np.isfinite(full).all(),'fourth coefficients')
    last={}
    mark=0
    r=fourth.R
    for key,(h,w) in fourth.DIMS.items():
        a=full[mark:mark+r*w].reshape(r,w)
        mark+=r*w
        z=full[mark:mark+r*h].reshape(h,r)
        mark+=r*h
        last[INDEX[key]]=(z,a)
    require(mark==len(full) and len(last)==120,'dimensions')
    return old+[last],hashes+[v['input_sha']]


def delta(arrays,i,sl,w,mask):
    require(1<=mask<=15 and len(arrays)==4 and 0<=i<len(SITES),'selection')
    d=library.delta(arrays[:3],i,sl,w,mask&7)
    if mask&8 and i in arrays[3]:
        x,a=arrays[3][i]
        z=x[sl]
        require(a.shape==(16,w) and z.shape==(len(d),16) and
                all(v.flags.c_contiguous and v.flags.aligned and v.dtype==np.float32 for v in (a,z)),'fourth tile')
        require(lib.product_tile(len(d),w,16,z.ctypes.data,a.ctypes.data,d.ctypes.data,2)==0,'fourth product')
    return d


def load(pipe):
    where=None if pipe else provisioned()
    rows=[]
    for i,r in enumerate(registry()):
        h,w=r['dimensions']
        buf=sys.stdin.buffer.read(2*h*w) if pipe else next(where)
        require(digest(buf).hex()==r['raw'],'input source')
        x=np.frombuffer(buf,'<u2').reshape(h,w)
        y=np.empty((h,w),'<u2')
        for sl in tiles(h):
            y[sl]=(x[sl].astype('<u4')<<16).view('<f4').astype('<f2').view('<u2')
        require(digest(y).hex()==r['initial'],'input conversion')
        rows.append(y)
        del buf,x
        if (i+1)%24==0:print('received',i+1,flush=True)
    require((not pipe or not sys.stdin.buffer.read(1)) and sum(v.size for v in rows)==VOLUME,'length')
    return rows


def addresses(y):
    words(y)
    pairs=coord(y)
    count=2*(len(pairs)//4)
    addr=np.empty(count,'u1')
    require(lib.group_addresses(y.size,y.ctypes.data,pairs.ctypes.data,count,addr.ctypes.data)==0,'table address')
    return addr
