"""Independent semantic oracle for all 81 input values."""
from itertools import product
import json
from pathlib import Path
from semantics import Grammar,result,FENCE
from translate import translate
from read_cases import need

PARTS=('complete','partial','empty')
GRID=tuple(product(range(-2,7),repeat=2))


def evaluate(a,b,i,j):
    if a>=0 and b>=0:
        return (max(a,b),min(a,b),abs(a-b),a+b)[i if i is not None else 3]
    if j is None:return None
    if a<0 and b<0:return -9
    return (-8,max(a,b),-3,0)[j]


def pointwise(src,i,j):
    try:
        tree=Grammar(src).program('count')
        answer=[result(tree,dict(a=a,b=b)) for a,b in GRID]
    except (ValueError,RecursionError):
        return dict(valid=False,passed=False,hits=[0]*3)
    required=[evaluate(a,b,i,j) for a,b in GRID]
    group=[(a<0)+(b<0) for a,b in GRID]
    hits=[sum(v==u and u is not None and g==k for v,u,g in zip(answer,required,group)) for k in range(3)]
    return dict(valid=True,hits=hits,passed=hits==([49,0,0] if j is None else [49,28,4]),tree=tree)


def audit(src,ended,i,j):
    raw=pointwise(src,i,j)
    try:
        tag,canonical=translate(src)
        fixed=pointwise(canonical,i,j)
    except (ValueError,TypeError,RecursionError,SyntaxError,OverflowError):
        tag='other'
        fixed=dict(valid=False,hits=[0]*3,passed=False)
    return dict(ended=ended,raw=raw,translation=tag,normalized=fixed,
                correct=ended and raw['passed'],recoverable=ended and fixed['passed'])
