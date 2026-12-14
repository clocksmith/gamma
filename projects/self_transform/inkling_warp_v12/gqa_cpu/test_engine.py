"""This input generator is only for the differential tests, never a performance score."""
import os,json
import numpy as np
import group_ops as g
import program12 as cl
from checked import independent_tree as tree,flat_program
from engine_gqa import Engine,reference
from program12 import require
from hashlib import shake_256


def make(seed,axis,mode,spread=256):
    stream=shake_256(b'GS12'+bytes([seed])).digest(4032)
    stack=[]
    for j,k in enumerate(g.SITES):
        z=stream[1344*j:1344*(j+1)]
        if spread==256:
            mags=bytes(b%128 for b in z[288:384])
            f=bytes(b if n%5>=3 or g.enable(mode)[n%5] else 0 for n,b in enumerate(z[384:]))
        else:
            mags=bytes(b%40+8 for b in z[288:384])
            f=bytes((b%25-12)%256 if n%5>=3 or g.enable(mode)[n%5] else 0 for n,b in enumerate(z[384:]))
        stack.append(g.Step(k,axis,mode,2,z[:288]+mags,f))
    return g.encode(stack)


def sample():
    data={}
    rng=np.random.Generator(np.random.PCG64(1338))
    for k in g.SITES:
        x=rng.integers(-(1<<18),1<<18,(32,3072),dtype=np.int32).astype('f4')
        x*=1./cl.GRID
        x[2,:128]=np.arange(-64,64,dtype='f4')/cl.GRID
        x[3,::63]=np.float32(.01)
        x[8,::61]=-0.
        x[0,::33]=np.float32(2**-24)
        x[7,::9]=np.float32(2.125)
        data[k]=x
    return data


def letter():
    """Deliberate overflow, including when first two sites are valid."""
    cols=[]
    for k in g.SITES:
        cols.append(g.Step(k,0,0,0,bytes(288)+bytes([1]*96),bytes((0,0,0,1,0))*g.BANDS))
    return g.encode(cols)


def check():
    path=os.environ['LIFT']
    data=sample()
    programs=[make(i,i%2,i//2) for i in range(10)]
    a,b,c,d=programs[6],programs[7],programs[9],programs[2]
    states=[(x,) for x in programs]+[(a,b),(a,b,c),(b,c),(c,),(d,c,a,b),(c,a,b),(d,b),(b,d),()]
    roots=reference(data,path,states)
    old=cl.anchors(data)
    record=[]
    for audit in (True,False):
        e=Engine(data,path,roots,audit,True)
        for stack in states:
            out=e.move(stack)
            require(tree(data)==roots[flat_program(stack)],'tree')
            record.append(out['digest'])
        require(old==e.final(),'flat')
    bad=sample()
    bad[23][0,0]=(cl.LIMIT-1)/cl.GRID
    witness=cl.anchors(bad)
    p=letter()
    e=Engine(bad,path,{():tree(bad),flat_program([p]):'0'*64},False,True)
    try:e.move((p,))
    except OverflowError:pass
    else:raise ValueError('expected overflow')
    require(old!=witness and e.final()==witness,'no partial commit')
    bad[23][1,0]=-np.inf
    try:Engine(bad,path,{():tree(bad)},False,True)
    except ValueError:pass
    else:raise ValueError('accepted infinity')
    x=sample()
    e=Engine(x,path,roots,True,True)
    broken=a[:-1]+bytes([a[-1]^1])
    try:e.move((broken,))
    except ValueError:pass
    else:raise ValueError('bad program accepted')
    require(e.final()==old,'bad input mutated weights')
    x[11][0,2]=2.
    try:e.move((a,))
    except RuntimeError:pass
    else:raise ValueError('missing prior verification')
    require(not e.healthy,'unhealthy session')
    print(json.dumps(dict(bits=e.vector,root=old,checks=len(record),states=record,overflow='rejected',
                malformed='rejected',infinite='rejected',foreign='rejected'),sort_keys=True))


if __name__=='__main__':check()
