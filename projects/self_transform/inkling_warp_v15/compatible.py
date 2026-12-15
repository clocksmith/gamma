"""Exact selection of independent changes to a finite top-k router.

Each alternative changes its own bias word in one fixed direction. Costs
are positive integers. All comparisons use the recorded FP32 tie rule.
"""
import itertools
import networkx as nx
import numpy as np


def need(ok, why):
    if not ok:
        raise ValueError(why)


def rank(scores,bias,k):
    return np.argsort(-(scores+bias),axis=1,kind='stable')[:,:k]


def inequalities(scores,chosen):
    """Adjacent selected-to-selected, then weakest selected to every outsider."""
    n,d=scores.shape
    k=chosen.shape[1]
    ii=np.arange(n)[:,None]
    outside=np.ones_like(scores,dtype=bool)
    outside[ii,chosen]=False
    rest=np.where(outside)[1].reshape(n,d-k)
    hi=np.hstack((chosen[:,:-1],np.broadcast_to(chosen[:,[-1]],rest.shape)))
    lo=np.hstack((chosen[:,1:],rest))
    return hi,lo,scores[ii,hi],scores[ii,lo]


def crossings(table,bias):
    i,j,a,b=table
    x=a+bias[i]
    y=b+bias[j]
    return (x<y) | ((x==y)&(i>j))


def candidates(scores,base,k,direction,power=14):
    """Largest individually admissible step up to 1/16 in units of 2^-18."""
    need(scores.dtype==base.dtype==np.float32 and np.isfinite(scores).all()
         and np.isfinite(base).all() and np.abs(base).max()<2,'finite grid')
    need(direction.shape==base.shape and (abs(direction)==1).all(),'directions')
    t=inequalities(scores,rank(scores,base,k))
    need(not crossings(t,base).any(),'base order')
    low=np.zeros(len(base),np.int32)
    high=np.full_like(low,(1<<power)+1)
    def adjust(steps):
        return base+(direction*steps).astype(np.float32)*np.float32(2.**-18)
    # Evaluate the two directions against original opponents, in parallel.
    for _ in range(power+1):
        mid=(low+high)//2
        b=adjust(mid)
        hi,lo,a,z=t
        orig_a,orig_z=a+base[hi],z+base[lo]
        new_a,new_z=a+b[hi],z+b[lo]
        fail=np.zeros(len(base),bool)
        fail[hi[(new_a<orig_z)|((new_a==orig_z)&(hi>lo))]]=True
        fail[lo[(orig_a<new_z)|((orig_a==new_z)&(hi>lo))]]=True
        high=np.where(fail,mid,high)
        low=np.where(fail,low,mid)
    need((high-low==1).all(),'monotone search')
    return t,adjust(low),low


def edges(table,changed,direction):
    bad=crossings(table,changed)
    a,b=table[:2]
    before,after=a[bad],b[bad]
    need((direction[before]<0).all() and (direction[after]>0).all(),'same-side crossing')
    return sorted(set(zip(before.tolist(),after.tolist())))


def cut(conflicts,values,direction):
    """Minimum-weight vertex cover. A feasible independent set plus dual flow."""
    positive=[i for i,v in enumerate(values) if v>0]
    graph=nx.DiGraph()
    src,sink=-1,-2
    graph.add_nodes_from([src,sink])
    inf=1+sum(map(int,values))
    for i in positive:
        a,b=(src,i) if direction[i]<0 else (i,sink)
        graph.add_edge(a,b,capacity=int(values[i]))
    for a,b in conflicts:
        need(direction[a]<0<direction[b] and values[a]>0 and values[b]>0,'non-bipartite')
        graph.add_edge(a,b,capacity=inf)
    residual=nx.algorithms.flow.preflow_push(graph,src,sink)
    # Reachability from the source follows arcs with residual capacity.
    reach={src}
    todo=[src]
    while todo:
        for b,v in residual[todo.pop()].items():
            if b not in reach and v['capacity']>v['flow']:
                todo.append(b)
                reach.add(b)
    keep=np.array([i in positive and ((i in reach)==(d<0)) for i,d in enumerate(direction)])
    flow=[(a,b,int(residual[a][b]['flow'])) for a,b in conflicts if residual[a][b]['flow']>0]
    verify(conflicts,values,keep,flow)
    return keep,flow


def verify(conflicts,values,keep,flow):
    # Every cover pays at least the sum of a nonnegative feasible edge packing.
    need(all(not (keep[i] and keep[j]) for i,j in conflicts),'conflict')
    used=[0]*len(values)
    available=set(conflicts)
    for a,b,w in flow:
        need((a,b) in available and w>0,'dual edge')
        used[a]+=w
        used[b]+=w
    need(all(x<=int(v) for x,v in zip(used,values)),'dual capacity')
    need(sum(w for _,_,w in flow)==sum(int(v) for i,v in enumerate(values) if not keep[i]),'optimality')


def exhaustive():
    """Small exact comparison including ties, cold experts and both directions."""
    rng=np.random.default_rng(5818)
    cases=sets=0
    for d,k in ((6,1),(7,3),(8,6)):
        for j in range(8):
            grid=2.**(-18 if j%2 else -9)
            scores=rng.integers(0,12,(9,d)).astype('f')*np.float32(grid)+np.float32(.5)
            base=rng.integers(-2,3,d).astype('f')*np.float32(grid)
            signs=rng.choice([-1,1],d)
            ref=rank(scores,base,k)
            t,z,steps=candidates(scores,base,k,signs)
            es=edges(t,z,signs)
            values=np.where(steps>0,rng.integers(1,80,d),0)
            opt,flow=cut(es,values,signs)
            high=0
            for mask in itertools.product((False,True),repeat=d):
                good=all(not(mask[i] and mask[j]) for i,j in es)
                truth=np.array_equal(ref,rank(scores,np.where(mask,z,base),k))
                need(good==truth,'exact order')
                if truth:
                    high=max(high,int(values@np.array(mask)))
                sets+=1
            need(high==int(values@opt),'exact maximum')
            cases+=1
    return cases,sets


if __name__=='__main__':
    print(exhaustive())
