"""Extra verification of unresolved intervals only. Never revises the registered verdict."""
from fractions import Fraction as F
from pathlib import Path
import json
import numpy as np
from proof_int import group,require,witness
from propose import float_block,approx,rationalize
from replay_rank import read

def refine(sites,name,k):
    blocks,thresholds=group(sites,name)
    raw=[float_block(z,thresholds) for z in blocks]
    left,right=F(0),F(1)
    traces=[]
    for _ in range(26):
        p=(left+right)/2
        calc=[approx(d,float(p)) for d in raw]
        vals,w,r=(np.concatenate([piece[i] for piece in calc]) for i in range(3))
        tail=np.argsort(-vals,kind='stable')[k:]
        a,b,t=(float(t[tail].sum()) for t in (w,r,vals))
        if max(a,b)<=1 or t>1:
            exact=witness(blocks,thresholds,p,[rationalize(d,p) for d in raw])
            z=exact.get('feasible')
            if exact['lower']>k:
                require(exact['lower']==k+1,'unexpected exclusion')
                return dict(rank=k+1,proof='exclusion',direction=exact['alpha'])
            if z and z['rank']<=k:
                require(z['rank']==k,'unexpected witness')
                return dict(rank=k,proof='feasible',direction=exact['alpha'],allocation=z['allocation'])
        if a>b:left=p
        else:right=p
    return dict(rank=None,proof='interval remains')

def extra(folder,verdict):
    report=[]
    for row in verdict['records']:
        i=row['index']
        for key,name in (('selected',verdict['choice']),('control',row['comparison'])):
            lo,hi=row[key]['real']
            if lo==hi:continue
            require(lo+1==hi,'need larger interval search')
            sites=[read(folder/f'{i:02d}-{s}.json') for s in (5,12,15,21)]
            report.append(dict(release=row['repo'],arm=name,interval=[lo,hi],check=refine(sites,name,lo)))
    return report
if __name__=='__main__':print(json.dumps(extra(Path('measured'),read('verdict.json')),indent=2))
