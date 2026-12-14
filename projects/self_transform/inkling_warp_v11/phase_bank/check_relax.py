"""Check via all sixteen additional bit patterns, eliminating permutations of four rows."""
from collections import Counter
from itertools import combinations_with_replacement,islice
from pathlib import Path
import math
import numpy as np

def need(cond):
    if not cond:raise ValueError('relaxation certificate')
def scores(rows):
    N=len(rows)
    pop=np.array([i.bit_count() for i in range(256)],'u1')
    d=np.full((N,256),13,'u1')
    z=np.arange(256,dtype='u1')
    for h in range(16):
        k=np.zeros(N,'u1')
        for i in range(4):
            if (h>>i)&1:k^=rows[:,i]
        np.minimum(d,h.bit_count()+pop[z^k[:,None]],out=d)
    return d.sum(1)

def read():
    rows=[list(map(int,u.split())) for u in Path('relax.txt').read_text().splitlines()]
    (count,best),cols,chosen,*hist=rows
    need(count==math.comb(23,8)==490314)
    return best,cols,chosen,dict(hist)

def check():
    best,cols,chosen,counts=read()
    it=combinations_with_replacement(range(16),8)
    rows=[]
    while chunk:=list(islice(it,8192)):
        val=np.array(chunk,dtype=np.uint16)
        out=np.stack([((val>>j)&1)@(2**np.arange(8)) for j in range(4)],axis=1).astype('u1')
        rows.append(out)
    roster=np.concatenate(rows,axis=0)
    arr,ind=np.unique(np.sort(roster,axis=1),axis=0,return_inverse=True)
    total=np.concatenate([scores(arr[z:z+512]) for z in range(0,len(arr),512)])
    all_costs=total[ind.ravel()].tolist()
    need(Counter(all_costs)==counts)
    i=all_costs.index(min(all_costs))
    need(roster[i].tolist()==chosen and best==all_costs[i] and
            cols==list(next(islice(combinations_with_replacement(range(16),8),i,None))))
    need(scores(roster[i:i+1]).item()==best)
    print('Relaxed scalar minimum across',len(roster),'generators',len(arr),'unique sorted rows',
          'cost',best,'per byte',best/256,'selected',chosen)
if __name__=='__main__':check()
