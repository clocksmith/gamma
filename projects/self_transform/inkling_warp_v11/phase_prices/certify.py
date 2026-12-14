"""Verify pointwise distance bounds and every serialized surviving profile."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


def need(a):
    if not a:
        raise ValueError('certificate error')


def physical(t):
    n=[2]*(4-t)+[3]*t
    pts=[tuple(reversed(a)) for a in product(*(range(v) for v in n[::-1]))]
    m=[sum(s==1 for s in q[4-t:]) for q in pts]
    edges=[]
    for s in pts:
        legal=[]
        for i,q in enumerate(pts):
            if all(abs(b-a)<2 for a,b in zip(s,q)):
                legal.append((sum(a!=b for a,b in zip(s,q)),i))
        legal.sort()
        need(len(legal)==3**m[len(edges)] * 2**(4-m[len(edges)]))
        need(sum(cost for cost,i in legal[:16])==[32,26,24,23,22][m[len(edges)]])
        edges.append(legal)
    return m,edges


def cost(edges,code):
    need(set(code)==set(range(16)))
    out=[]
    for candidates in edges:
        seen=0;total=0
        for d,i in candidates:
            k=1<<code[i]
            if not seen&k:
                total+=d
                seen|=k
                if seen==65535:break
        need(seen==65535)
        out.append(total)
    return bytes(out)


def validate(data,table):
    t=data['t']
    m,edges=physical(t)
    n=len(m)
    turn=cost(edges,table['code'])
    need(turn.hex()==data['price'])
    raw=Path(f'profile{t}.bin').read_bytes()
    size=1+n*2
    need(len(raw)==size*data['retained']==data['bytes'] and sha256(raw).hexdigest()==data['sha256'])
    prices=[]
    for i in range(0,len(raw),size):
        p=raw[i+1:i+1+n]
        v=raw[i+1+n:i+size]
        need(raw[i]<6 and p==cost(edges,v))
        prices.append(p)
    need(prices==sorted(set(prices)))
    free=bytes(map(min,zip(*prices)))
    need(all(free[i]==data['free'][j] for i,j in enumerate(m)))
    need(all(32==v for v,j in zip(turn,m) if j==0))
    for k,y in [('table',turn),('free',free)]:
        need(data['costs'][k]==[sum(y),sum(a<<b for a,b in zip(y,m))])
    need(data['wins']==sum(x<y for x,y in zip(turn,free)))
    need(data['ties']==sum(x==y for x,y in zip(turn,free)))
    need(data['wins']+data['ties']+data['behind']==n)
    return min(x-y for x,y in zip(turn,free)),max(x-y for x,y in zip(turn,free))


if __name__=='__main__':
    R=json.loads(Path('profiles.json').read_bytes())
    W=json.loads(Path('../phase_four/classes.json').read_bytes())
    for u,v in zip(R,W,strict=True):
        print(u['t'],validate(u,v))
