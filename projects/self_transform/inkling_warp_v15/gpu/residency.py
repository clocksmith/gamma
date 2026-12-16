"""Offline bounds from outer ID readbacks. No alternative execution implied."""
from collections import Counter
import json
from pathlib import Path
import sys

from orders import orders

LAYERS=tuple(range(6))+tuple(range(18,24))
W,S=3981312,248832
LIMIT=256
assert LIMIT*(W+S)==1082916864


def keys(layer,ids,scales):
    wide=(layer>=20) != scales
    count=2 if wide else 1
    for e in sorted(set(ids)):
        key=layer*256+2*e
        for j in range(count):
            # Real address, logical page. Physical scales have inverse width.
            yield count*e+j,key+j


def direct(calls):
    # Doppler reloads both halves of a wide row if either one is missing.
    cold=transferred=0
    for scales,b in [(False,W),(True,S)]:
        slots=[-1]*LIMIT
        for i,ids in enumerate(calls):
            l=LAYERS[i%12]
            t=list(keys(l,ids,scales))
            width=2 if (l>=20)!=scales else 1
            cold+=b*len(t)
            for k in range(0,len(t),width):
                row=t[k:k+width]
                if any(slots[j]!=p for j,p in row):
                    transferred+=width*b
                    for j,p in row:
                        slots[j]=p
    return cold,transferred


def simulate(calls,scales,prior=None,capacity=LIMIT):
    # Each step requires all named equal-size parts at once. Future policy
    # is the relaxed optimum in this model. Ties are deterministic.
    loads={k:0 for k in ('lru','freq','prior','future')}
    state={k:set() for k in loads}
    ahead={}
    following=[None]*len(calls)
    table=[{p for _,p in keys(LAYERS[i%12],r,scales)} for i,r in enumerate(calls)]
    for i in reversed(range(len(calls))):
        r=table[i]
        following[i]={x:ahead.get(x,len(calls)) for x in r}
        ahead.update(dict.fromkeys(r,i))
    seen=Counter()
    age={}
    soon={}
    for i,r in enumerate(table):
        assert len(r)<=capacity
        soon.update(following[i])
        seen.update(r)
        age.update(dict.fromkeys(r,i))
        rules={'lru':lambda p:(age[p],p),'freq':lambda p:(seen[p],age[p],p),
               'prior':lambda p:((prior or {}).get(p,0),age[p],p),
               'future':lambda p:(-soon[p],p)}
        for k,rule in rules.items():
            cache=state[k]
            loads[k]+=len(r-cache)
            cache.update(r)
            over=len(cache)-capacity
            if over>0:
                cache.difference_update(sorted(cache-r,key=rule)[:over])
            assert r<=cache and len(cache)<=capacity
    assert loads['future']==min(loads.values())
    return loads,seen


def run(folder):
    rows=list(map(json.loads,(folder/'events.jsonl').read_text().splitlines()))
    assert rows[-1]['event']=='complete'
    result=[]
    for arm in ('fresh','timed','shots'):
        qs=[r for r in rows if r.get('kind')=='code' and r['arm']==arm]
        assert len(qs)==16
        previous={False:Counter(),True:Counter()}
        for i,q in enumerate(qs):
            seq=orders(folder,q)
            full,actual=direct(seq)
            p=q['page']
            assert (full,actual)==(p['coldBytes'],p['upload'])
            counts=Counter()
            for scale,size in [(False,W),(True,S)]:
                y,obs=simulate(seq,scale,previous[scale])
                counts.update({k:v*size for k,v in y.items()})
                previous[scale].update(obs)
            result.append(dict(arm=arm,index=i,order=p['orders'],cold=full,actual=actual,**counts))
    print(json.dumps(result,indent=1,sort_keys=True))


if __name__=='__main__':
    run(Path(sys.argv[1]))
