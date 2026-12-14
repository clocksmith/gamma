"""Synthetic tests only. No calibration patterns or model tensors."""
from functools import lru_cache
import hashlib
from itertools import product
import numpy as np
import choose_graph as prod
from graphs import FAMILIES, R, L, PAY, need, edges, menu
from recover_graph import degree_chain, assign, read, every_arm


def rejects(f,*args):
    try:f(*args)
    except ValueError:return
    raise AssertionError('accepted corrupted data')


def literal(kind,seed,b,adj):
    for mode,(verts,r) in enumerate(zip(adj,R),start=1):
        if degree_chain(verts,b,r+(kind=='graph')) is not None:return mode
    return 0


def trial():
    rng=np.random.default_rng(101509)
    samples=(rng.uniform(size=(32,604))<np.linspace(0,1,32)[:,None]).astype('u1')
    checks=0
    need(PAY[0]==600 and all(2**n<=3**(L-r)<2**(n+1) for n,r in zip(PAY[1:],R)))
    for kind in FAMILIES:
        for seed in (0,7,31):
            adj=[edges(kind,seed,r) for r in R]
            enc=menu(kind,seed)
            project=prod.modes(enc,samples)
            need(project[0]==1 and project[-1]==0)
            for y,m in zip(samples,project,strict=True):
                v=list(map(int,y[4:]))
                need(literal(kind,seed,v,adj)==m)
                if m>0:
                    r=R[m-1]
                    label=rng.integers(0,3,size=L-r).tolist()
                    ban=[int(rng.integers(0,3)) if b else -1 for b in v]
                    actual=assign(kind,seed,r,ban,label)
                    need(read(kind,seed,r,actual)==label)
                    if kind=='graph':
                        # All possible root phases must return the same message.
                        for root in range(3):
                            z={adj[m-1][0][0]:root}
                            for (u,w),f in zip(adj[m-1][:r],actual):
                                z[w]=(z[u]-f)%3
                            need([(f-z[u]+z[w])%3 for (u,w),f in zip(adj[m-1][r:],actual[r:])]==label)
                checks+=1
    return checks


def damaged():
    a=menu('graph',0)
    z=np.zeros((1,604),'u1')
    for bad in ((197,0,255),(0,0,255),(255,0,1),(1,255,0),(1,2,2),(0,1,198)):
        x=a.copy();x[-1,-1,:]=bad;rejects(prod.modes,x,z)
    for i in (0,4,603):
        b=z.copy();b[0,i]=2;rejects(prod.modes,a,b)
    rejects(prod.modes,a,z[:0])
    rejects(prod.modes,a,z.astype('f4'))
    rejects(prod.modes,a,z[:,::-1])
    v=dict(family='graph',seed=0,values=[0]*32,graph=hashlib.sha256(a).hexdigest())
    need(prod.approved('graph',v) is a)
    for d in ({'family':'two'},{'seed':1},{'values':[1]},{'graph':'0'*64}):
        rejects(prod.approved,'graph',v|d)
    rejects(read,'graph',0,6,[1]*599+[3])
    rejects(assign,'graph',0,6,[2]*600,[0]*594)
    rejects(assign,'graph',0,6,[-1]*600,[3]*594)
    rejects(assign,'graph',0,6,[-2]*600,[0]*594)
    rejects(read,'two',1,6,[1]*599)
    rejects(edges,'graph',32,6)
    rejects(edges,'graph',0,2)


if __name__=='__main__':
    print('Independent phase recovery',every_arm())
    print('Menu decisions reproduced',trial())
    damaged()
    print('Rejected invalid labels, restrictions, menu tables and hashes.')
