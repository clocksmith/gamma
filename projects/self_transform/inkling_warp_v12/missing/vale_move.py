"""Measure movement from the unedited words, with no access to prompt scores."""
from __future__ import annotations
from fractions import Fraction
from collections import defaultdict
from hashlib import sha256
import math
import numpy as np
import torch as t
from program12 import H,W,GRID,require
from vale_packet import SITES,Instruction,encode,decode,bands
from group_fit import INDEX
import derivative as d

def energy(w,spec,v):
    xidx,yidx=INDEX[0]
    total=lost=count=0
    hasher=sha256()
    for off in range(0,H,d.TILE):
        base=w[off:off+d.TILE]
        x,y,ok=spec.tile(base,v,(xidx,yidx),off)
        lost+=int((~ok).sum())
        check=base.clone()
        for coord,columns in ((x,xidx),(y,yidx)):
            src=base.index_select(1,columns)
            code=((coord.double()-src.double())*GRID).long()
            require(bool((code.abs()<2**25).all()),'movement range')
            # Sum with exact integer arithmetic in each row, then widen to Python.
            require(1024*2**50<2**63,'safe row')
            total+=sum(code.square().sum(1).tolist())
            count+=int((code!=0).sum())
            check.index_copy_(1,columns,coord)
        hasher.update(memoryview(check.numpy()).cast('B'))
    return dict(energy=total,skipped=lost,moved=count,sha=hasher.hexdigest(),
                norm=math.sqrt(total)/GRID)


def cost_table(w,op):
    # A scalar coefficient contributes row^2 once per eligible covered coordinate.
    require(op.name=='shift','shift fit')
    xidx,yidx=INDEX[0]
    u=op.sections()[0].expand()[:H].astype('i8')
    freq=np.zeros(1024,dtype='i8')
    for lo in range(0,H,d.TILE):
        v=w[lo:lo+d.TILE]
        ok=(d.eligible(v[:,xidx])&d.eligible(v[:,yidx])).numpy()
        freq+=(ok*(u[lo:lo+len(v),None]**2)).sum(0)
    out=np.zeros(480,dtype='i8')
    np.add.at(out,bands(480),freq)
    return np.repeat(out,2)


def solve(values,freq,target):
    # All nonnegative scalar multipliers, with ties away and saturation at 127.
    # Search analytically at their breakpoints. The objective is a norm only.
    need=math.sqrt(target)
    bins=defaultdict(int)
    for v,f in zip(values,freq,strict=True):
        if v:bins[abs(int(v))]+=int(f)
    changes=defaultdict(int)
    for v,f in bins.items():
        for j in range(127):changes[Fraction(2*j+1,2*v)]+=(2*j+1)*f
    best=(need,0,Fraction(),0)
    units=0
    for scale,cost in sorted(changes.items()):
        units+=cost
        for shift in range(6):
            current=units<<(2*shift)
            best=min(best,(abs(math.sqrt(current)-need),shift,scale,current))
    _,power,a,units=best
    c=np.array([int(np.sign(int(x)))*min(127,(2*abs(int(x))*a.numerator+a.denominator)//(2*a.denominator))
                for x in values],dtype='i1')
    confirm=sum(int(k)**2*int(f) for k,f in zip(c,freq,strict=True))<<(power*2)
    require(confirm==units,'scale mismatch')
    return c,dict(energy=units,target=target,power=power,numerator=a.numerator,denominator=a.denominator,
                  ratio=math.sqrt(units/target) if target else None,
                  matched=bool(target and abs(math.sqrt(units/target)-1)<=.05),breakpoints=len(changes))


def match(layers,source,reference):
    parts=[]
    details={}
    for step in decode(source):
        k=step.site
        column=np.frombuffer(step.values[384:],dtype='i1')
        costs=cost_table(layers[k],step)
        next_column,info=solve(column,costs,reference[k]['energy'])
        details[k]=info
        parts.append(Instruction(k,'shift',info['power'],step.values[:384]+next_column.tobytes()))
    return encode(parts),details
