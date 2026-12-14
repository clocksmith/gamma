"""Mandatory numerical gate before handing a model projection to the hybrid runtime."""
from pathlib import Path
import os,sys,hashlib,json,time
import numpy as np
from generate12 import network,cpu_tree
from test_engine import make,letter
import group_ops as g
from program12 import anchors,require
from pipe_gqa import Client,register,tree

STATES=('','A','AB','B','','B','BA','A','')


def pair(n):
    src=make(n,n,3,25)
    # Hold the boundary sentinel untouched by both legitimate programs.
    seq=[g.Step(s.site,s.axis,s.mode,s.shift,s.rows,bytes(5)+s.factors[5:]) for s in g.decode(src)]
    return g.encode(seq)


def event(kind,**x):
    print(json.dumps(dict(kind=kind,**x),allow_nan=False,sort_keys=True),flush=True)


def test():
    ref=network(11)
    import struct
    assert tree(ref,11)==cpu_tree(ref.tobytes()+struct.pack('<4sIII',b'CL12',11,16,3072))
    w={k:network(k,2304) for k in g.SITES}
    w[23][0,0]=np.float32(2-2**-23)
    packets={'A':pair(0),'B':pair(1),'X':letter()}
    records=register(w,packets,STATES)
    # X is a negative test. A preflight fault must leave the incoming digests.
    bad=g.sha(packets['X']).hex()
    records['roots'][bad]=['0'*64]*3
    cpu=g.Runtime(w,os.environ['LIFT'])
    try:cpu.move([packets['X']])
    except OverflowError:pass
    else:raise ValueError('expected preflight rejection')
    root=anchors(w)
    require(root==records['flat'][''],'partial CPU write')
    event('registration',record=records,programs={k:g.sha(p).hex() for k,p in packets.items()})
    if sys.argv[1:]==['--host']:return
    require(sys.argv[1:]==['--device'],'mode')
    rng=np.random.default_rng(316)
    adapters={f'r{r}':{k:(rng.normal(0,.04,(r,3072)).astype('f4'),
                rng.normal(0,1.,(2304,r)).astype('f4')) for k in g.SITES} for r in (1,4)}
    with Client() as v:
        event('ready',record=v.first)
        v.provision(w,packets,records)
        event('opened',record=v.bound)
        for tag,ad in adapters.items():event('loaded',name=tag,record=v.attach(tag,ad))
        event('move',record=v.move('X',1))
        maxima=[]
        for idx,name in enumerate(STATES):
            if idx:
                cpu.move([packets[x] for x in name])
                event('move',record=v.move(name))
            require(cpu.sha==records['flat'][name],'host reference')
            for m in (1,7,64):
                for k in g.SITES:
                    x=rng.normal(0,1.,(m,3072)).astype('f4')
                    # This extra memory exists for the generated reference gate only.
                    expected=x.astype('f8')@w[k].astype('f8').T
                    for serve in ([(),('r1',),('r4',),('r1','r4')] if idx==0 else [()]):
                        z=expected.copy()
                        for tag in serve:
                            a,b=adapters[tag][k]
                            z+=x.astype('f8')@a.T@b.T
                        y=v.read(k,x,serve)
                        e=float(np.linalg.norm(z-y)/np.linalg.norm(z))
                        event('product',index=idx,state=name,layers=serve,site=k,rows=m,
                              error=e,peak=float(np.abs(z-y).max()),device_ms=v.calls[-1][2])
                        require(e<.0001,'device product')
                        maxima.append(e)
        require(cpu.sha==cpu.root==root,'CPU')
        event('finish',record=v.finish(),peak=max(maxima),count=len(maxima))


if __name__=='__main__':test()
