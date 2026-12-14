"""A deterministic differential test of checked.py against the existing scalar path."""
from itertools import product
import json,os
import numpy as np
import program12 as cl
import checked as f
from time import perf_counter

def make(rng,k,axis,mode,layout,shift=2,limit=127):
    n,m=cl.OPTIONS[layout]
    u=rng.integers(-limit-1,limit+1,n,dtype=np.int8)
    v=rng.integers(-limit-1,limit+1,(m,5),dtype=np.int8)
    for j,on in enumerate(cl.enable(mode)):
        if not on:v[:,j]=0
    return cl.Step(k,axis,mode,shift,layout,u.tobytes(),v.tobytes())


def reference(matrix,path,sequence,small=False):
    """Set up the reference table by executing the slower validated implementation."""
    t=perf_counter()
    rt=cl.Runtime(matrix,path,mini=small)
    roots={():f.independent_tree(matrix)}
    for q in sequence:
        rt.move(q)
        value=f.independent_tree(matrix)
        cl.require(roots.setdefault(f.flat_program(q),value)==value,'oracle mismatch')
    cl.require(not rt.active and rt.root==rt.sha,'return to origin')
    return roots,perf_counter()-t


def fixture(rng,h,limit=1100000):
    w=rng.integers(-limit,limit,(h,cl.W)).astype('f4')*np.float32(2**-23)
    w[::4,::23]=-.0
    w[1::5,::37]=.00000053
    w[::8,3::53]=3.5
    w[2::7,9::59]=np.float32(-1e-44)
    return w


def oracle(path):
    rng=np.random.default_rng(57)
    # Saved copies are used in this generated test only, as a per-word oracle.
    matrix={k:fixture(rng,32) for k in (11,17,23)}
    trusted={k:w.copy() for k,w in matrix.items()}
    slow=cl.Runtime(trusted,path,mini=True)
    count=0
    proof=0
    for axis,other,mode,layout in product(range(3),range(2),range(5),range(2)):
        a=cl.encode([make(rng,k,axis,mode,layout,shift=5) for k in matrix])
        b=cl.encode([make(rng,k,(axis+other)%3,(mode+2)%5,layout) for k in [11,17]])
        seq=[[a],[a,b],[b],[b,a],[a],[]]
        expected,_=reference(matrix,path,seq,True)
        fast=f.Checked(matrix,path,expected,full_check=bool(other),small=True)
        for q in seq:
            slow.move(q)
            info=fast.move(q)
            count+=1
            proof+=info['static']
            for k in matrix:
                cl.require(np.array_equal(matrix[k].view('u4'),trusted[k].view('u4')),'word')
        fast.final()
    v=np.zeros((16,3072),np.float32)
    v[0,0]=(2**24-1)*2.**-23
    unit=bytes([1])*24
    def shift(j):
        return cl.Step(j,0,0,0,0,unit,bytes([0,0,0,1,0])*24)
    only=cl.encode([shift(11),shift(17)])
    store={11:np.zeros_like(v),17:v}
    roots={():f.independent_tree(store),f.flat_program([only]):'00'*32}
    state=f.Checked(store,path,roots,small=True)
    # The first site would succeed. The last site's single overflow must reject both.
    try:state.move([only])
    except OverflowError:pass
    else:raise ValueError('overflow admission')
    state.final()
    still=cl.encode([cl.Step(17,0,0,0,0,unit,bytes([0,0,0,0,1])*24)])
    table,_=reference(store,path,[[still],[]],True)
    alternate=f.Checked(store,path,table,small=True)
    cl.require(not alternate.move([still])['static'],'must exercise fallback')
    alternate.move([])
    alternate.final()
    store[11][0,1]=.2
    try:alternate.move([still])
    except RuntimeError:pass
    else:raise ValueError('prior mutation missed')
    cl.require(not alternate.healthy,'unsafe retry')
    store[11][0,1]=np.nan
    try:f.Checked(store,path,table,small=True)
    except ValueError:pass
    else:raise ValueError('nonfinite accepted')
    store[11][0,1]=0.
    table[f.flat_program([still])]='01'*32
    poisoned=f.Checked(store,path,table,small=True)
    try:poisoned.move([still])
    except RuntimeError:pass
    else:raise ValueError('wrong destination')
    cl.require(not poisoned.healthy,'wrong destination not blocked')
    return dict(compared=count,proved=proof,bits=fast.vector,root=fast.orig)


if __name__=='__main__':
    print(json.dumps(oracle(os.environ['LIFT']),indent=1,sort_keys=True))
