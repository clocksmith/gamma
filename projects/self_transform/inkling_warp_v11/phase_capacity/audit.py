"""No large powers: bound each log2 from above and below with integer powers."""
from pathlib import Path
from json import loads,dumps
from collections import Counter
from functools import lru_cache
import math,sys

def read(path):
    return loads(Path(path).read_bytes())


@lru_cache(None)
def cap(choices,length,pairs):
    """Floor bytes upper ("max") and lower ("min") rounded enclosing a rate ceiling."""
    n=choices.bit_length()-1
    # The leading binary digits of a normalized logarithm are determined by
    # successive squaring. Enclose the current significand with directed errors.
    unit=1<<384
    a=(choices*unit)>>n
    b=a
    assert a<<n==choices*unit
    den=1
    for _ in range(48):
        if a==b==unit:
            q=(n*pairs)//(8*length*den)
            return q,q
        step=den*length*8
        if ((n+1)*pairs)//step==(n*pairs)//step:
            q=(n*pairs)//step
            return q,q
        a=a*a//unit
        b=(b*b+unit-1)//unit
        n*=2;den*=2
        if a>=2*unit:
            a//=2;b=(b+1)//2
            n+=1
        elif b>=2*unit:
            raise ValueError("uncertain logarithm")
    raise RuntimeError("insufficient precision")


def assess(home):
    info=read(home/'input.json')
    uid=info['bytes']
    size=sum(z['bytes'] for z in info['source'])
    assert uid==size+3*46 and all(z['bytes']==min(c['size'] for c in z['stats']) for z in info['source'])
    pairmax=info['volume']//2
    bounds=read('capacities.json')['bounds']
    validated=read(home.parent/'verdict.json')
    assert validated['compressed']==uid and validated['tests']['exact']
    destinations={}
    for i in range(10):
        u=read(home/f'3-{i}.json')
        if u['new']==0:continue
        m=validated['reports']['3']['moves'][i]['metrics']
        group=u['new']
        counts=Counter()
        missed=[]
        for q in u['proof']:
            a=q['metrics']
            room=a['pairs']//3*4//8
            # Any one of the 64-row strips may have fewer than 3 complete pairs
            # at its end. Pooling the projection only helps the comparison.
            need=a['body']+a['rank_bytes']+133*a['strips']
            if need>room:missed.append((q['site'],need-room))
            counts.update(a)
        for k in ('pairs','body','rank_bytes','strips'):assert counts[k]==m[k]
        assert m['body']==uid and len(u['proof'])==120
        record=dict(pairs=m['pairs'],used_phase=m['used'],tape=m['rank_bytes'],frames=m['strips']*133,
            available=m['pairs']//3*4//8,body=uid,short=missed)
        record['difference']=uid+record['tape']+record['frames']-record['available']
        assert record==destinations.setdefault(group,record)
    assert set(destinations)==set(range(1,8))
    out={}
    for key in ('unrestricted','binary'):
        rs=[]
        for b in bounds:
            options,n=b[key]
            lo,hi=cap(options,n,pairmax)
            assert hi<size or lo>=size,'inconclusive approximation'
            rs.append([b['p'],options,n,lo,hi,hi<size])
        out[key]=dict(values=rs,last=max((v[0] for v in rs if v[-1]),default=0))
    return dict(body=size,overhead=uid-size,pairmax=pairmax,alphabet=out,active=destinations,
         three=pairmax//3*4//8,remains_to_test=not any(a['short'] for a in destinations.values()))


if __name__=='__main__':print(dumps(assess(Path(sys.argv[1])),sort_keys=True,indent=2))
