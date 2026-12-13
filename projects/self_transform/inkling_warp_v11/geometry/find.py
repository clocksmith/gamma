"""Generate proof objects. The checker never calls this code or the LP solver."""
from itertools import combinations
from math import lcm
from fractions import Fraction
from pathlib import Path
import json
from scipy.optimize import linprog

def vec(task,code):
    if task=='S3':
        return [int(i<int(code)) for i in range(3)]
    return list(map(int,code.ljust(4,'0') if task=='S4' else code))

def integer(x):
    vals=[Fraction(float(v)).limit_denominator(10000) for v in x]
    den=lcm(*(v.denominator for v in vals))
    return [int(v*den) for v in vals]

def subset_rows(c,pairs,mode):
    out=[]
    for i in c:
        plus,minus=pairs[i]
        if mode=='ordered':
            out.append(([x-y for x,y in zip(plus,minus)],i,'gap'))
        else:
            out.append((plus+[1],i,'pos'))
            out.append(([-v for v in minus]+[-1],i,'neg'))
    return out

def solve(pairs,mode):
    cuts=[]
    masks=[]
    # The first feasible subset in decreasing size is optimal.
    for count in range(16,-1,-1):
        for group in combinations(range(16),count):
            mask=sum(1<<v for v in group)
            if any(mask&u==u for u in masks):continue
            rows=subset_rows(group,pairs,mode)
            a=[r[0] for r in rows]
            d=len(a[0])
            dual=linprog([1]*len(a),A_eq=list(zip(*a))+[[1]*len(a)],b_eq=[0]*d+[1],method='highs')
            if dual.success:
                ints=integer(dual.x)
                cut=[[i,sign,w] for (_,i,sign),w in zip(rows,ints) if w]
                used=sorted({i for i,_,_ in cut})
                assert used and all(sum(z*w for z,w in zip(column,ints))==0 for column in zip(*a))
                masks.append(sum(1<<i for i in used))
                cuts.append(cut)
            else:
                assert dual.status==2
                primal=linprog([0]*d,A_ub=[[-v for v in r] for r in a],b_ub=[-1]*len(a),bounds=(None,None))
                assert primal.success
                w=integer(primal.x)
                return dict(count=count,weights=w,cuts=cuts)

data=json.loads(Path('data.json').read_text())
result={}
for k in ('S1','S2','S3','S4'):
    items={(r['pair'],r['gold']):vec(k,r['cell']) for r in data if r['split']=='val' and r['task']==k}
    pairs=[(items[i,'YES'],items[i,'NO']) for i in range(16)]
    result[k]={mode:solve(pairs,mode) for mode in ['ordered','complete']}
print(json.dumps(result,separators=(',',':')))
