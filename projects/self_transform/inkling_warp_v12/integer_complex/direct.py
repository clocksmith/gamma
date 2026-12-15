"""Independent destinations from the original BF16 stream in 32-row blocks.

No C calls, live changes or stored model. The target for error uses the same
all-address centers and transparent remainder as precision/precision_math.py.
"""
from __future__ import annotations
import sys,hashlib,json
from pathlib import Path
from functools import lru_cache
import numpy as np
import group_ops as gs
import oracle as o
import pooled

ROOT=Path(__file__).resolve().parent
NAMES=dict(A='sibling',B='cross',C='real')
ACTIVE=('','A','B','C','AB','AC','BC','ABC')
PAIRS=('AB','AC','BC')
WIDTH=3072
ROWS=2304
F=1<<23
U=1<<14
IX=np.array([384*g+c for g in range(8) for c in range(128)])
BANDS=24*(IX//384)+24*(IX%128)//128
LUT=np.array([int(k) for k in (ROOT/'../lifts/cycle.inc').read_text().split(',') if k.strip()],dtype='i8')
need=o.need


def packets():
    return {k:(ROOT/'../generation/functions-run'/(v+'.bin')).read_bytes() for k,v in NAMES.items()}


def rnd(z):
    return (np.sign(z)*np.floor(abs(z)+.5)).astype('i8')


@lru_cache(maxsize=9)
def prep(op):
    v=np.frombuffer(op.factors,'i1').reshape(192,5)[BANDS].astype('i8')
    a,p,q,tx,ty=v.T
    a=a*16
    if op.mode==3:
        b=rnd(2.*a/(1.+np.square(a/float(U))))
        c=a
    else:
        need(op.mode==4,'addressable modes')
        b,c=p*16,q*16
    j=384*((IX//384)^op.axis)+128+IX%128
    rows=np.array([(1-2*((op.rows[r//8]>>(r%8))&1))*op.rows[288+r//24]*(1<<op.shift)
                      for r in range(ROWS)],dtype='i8')
    return a,b,c,p,q,tx,ty,j,rows


def edit(w,op,first,factor,limits):
    # factor = physical size of one grid step measured in Q23 increments.
    def seen(z):
        limits[0]=min(limits[0],int(z.min()))
        limits[1]=max(limits[1],int(z.max()))
        return z
    def wave(z,gain):
        b=np.floor(z*factor/1024.+.5).astype('i8')%1024
        return rnd((LUT[b]*gain*256)/(U*factor))
    a,b,c,p,q,tx,ty,j,rows=prep(op)
    v=w.copy()
    x=v[:,IX]
    y=v[:,j]
    x=seen(x-rnd(a*y/U))
    y=seen(y+rnd(b*x/U))
    x=seen(x-rnd(c*y/U))
    if op.mode==3:
        x=seen(x+wave(y,p))
        y=seen(y+wave(x,q))
    row=rows[first:first+len(w),None]
    v[:,IX]=seen(x+rnd(row*tx/factor))
    v[:,j]=seen(y+rnd(row*ty/factor))
    return v


def new():
    return dict(flat=hashlib.sha256(),tree=hashlib.sha256(),changed=0,energy=0.,error=0.,peak=0.)


def add(stats,words,base,diff,target):
    raw=words.astype('<i2')
    stats['flat'].update(raw)
    stats['tree'].update(hashlib.sha256(raw).digest())
    stats['changed']+=int(np.count_nonzero(words!=base))
    stats['energy']+=float(np.sum(target*target,dtype='d'))
    stats['error']+=float(np.sum(diff*diff,dtype='d'))
    stats['peak']=max(stats['peak'],float(np.abs(diff).max()))


def document(st):
    for k in ('flat','tree'):st[k]=st[k].hexdigest()
    return st


def reference(src):
    p=packets()
    book={k:gs.decode(v) for k,v in p.items()}
    tab,_=o.derive()
    pinned=o.read(ROOT/'../integer_bridge/grouped.json')['sites']
    output={'packets':{k:o.sha(v) for k,v in p.items()},'sites':{}}
    for s,site in enumerate(gs.SITES):
        name=str(site)
        tags=('side','inside')
        stats={t:{m:new() for m in ACTIVE} for t in tags}
        different={t:dict.fromkeys(PAIRS,0) for t in tags}
        ops={k:v[s] for k,v in book.items()}
        exponents=[]
        raw=hashlib.sha256()
        narrow=[0,0]
        deep=[0,0]
        for first in range(0,ROWS,32):
            buf=src.read(32*WIDTH*2)
            raw.update(buf)
            inp=np.frombuffer(buf,'<u2').reshape(32,WIDTH)
            e,scale,plain,inside,_=pooled.pooled(inp,tab)
            exponents.append(e)
            source=o.floats(inp).astype('d')
            center=np.floor(source*F+.5).astype('i8')
            dense={'':center}
            states={'side':{'':plain.astype('i8')},'inside':{'':inside.astype('i8')}}
            for m in ACTIVE:
                if m:dense[m]=edit(dense[m[:-1]],ops[m[-1]],first,1.,deep)
                target=(dense[m]-center)/F
                for t in tags:
                    store=states[t]
                    if m:store[m]=edit(store[m[:-1]],ops[m[-1]],first,F*scale,narrow)
                    v=store[m]
                    add(stats[t][m],v,store[''],v*scale-source-target,target)
                    if m in PAIRS:
                        alt=edit(store[m[1]],ops[m[0]],first,F*scale,narrow)
                        different[t][m]+=int(np.count_nonzero(v!=alt))
        e=np.concatenate(exponents)
        need(raw.hexdigest()==pinned[name]['source'] and o.sha(e)==pinned[name]['shifts'],'wrong model')
        need(-32768<=narrow[0]<=narrow[1]<=32767,'narrow overflow')
        need(-2*F<deep[0]<=deep[1]<2*F,'reference overflow')
        docs={t:{m:document(v) for m,v in stats[t].items()} for t in tags}
        for t,key in zip(tags,('grid','carried')):
            need(docs[t]['']['flat']==pinned[name]['targets'][''][key],'idle base')
        output['sites'][name]=dict(source=raw.hexdigest(),emin=int(e.min()),emax=int(e.max()),
             exponents=o.sha(e),extrema=narrow,deep=deep,commutator=different,results=docs)
        print(site,'extrema',narrow,'step exponents',int(e.min()),int(e.max()),file=sys.stderr,flush=True)
    need(not src.read(1),'source length')
    return output


if __name__=='__main__':
    need(sys.argv[1:]==['--stream'],'mode')
    print(json.dumps(reference(sys.stdin.buffer),sort_keys=True,indent=1,allow_nan=False))
