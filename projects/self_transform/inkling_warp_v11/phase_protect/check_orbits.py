"""Independent finite audit. No need to recognize the inductive rule."""
from itertools import combinations,product
import json,hashlib
from orbits import relative,common

def check(x):
    if not x:raise AssertionError('blocked command')

def forbidden(n,keep):
    masks={}
    for i in range(n):
        for v in range(int(keep),3):
            masks[(i,v)]=1<<len(masks)
    # One bit per unavailable choice. Include singles and the empty pattern.
    trials=[()]+[(k,) for k in masks]+[(a,b) for a,b in combinations(masks,2) if a[0]!=b[0]]
    flags={k:0 for k in masks}
    for i,r in enumerate(trials):
        for j in r:flags[j]|=1<<i
    return len(trials),flags

def inspect(n,rule,keep):
    count,flags=forbidden(n,keep)
    universe=list(product(range(3),repeat=n))
    rows={}
    prices={}
    for word in universe:
        u=0
        for i,a in enumerate(word):u|=flags.get((i,a),0)
        rows[word]=u
        zeros=word.count(0)
        prices[word]=n+zeros+int(zeros==n-1)+2*n*int(zeros==n) if keep else 1
    denominator=4*n if keep else 3
    upper=sum(prices.values())//denominator
    checked=0
    if n<=3:
        for k in (1,2,3):
            for tiny in combinations(universe,k):
                if sum(prices[v] for v in tiny)>=denominator:continue
                out=(1<<count)-1
                for v in tiny:out&=rows[v]
                check(out!=0)
                checked+=1
    h=hashlib.sha256()
    used=set()
    qty=0
    for cmd in rule:
        rem=(1<<count)-1
        for word in cmd:
            check(word not in used and word in rows)
            used.add(word)
            rem&=rows[word]
        check(rem==0 and sum(prices[w] for w in cmd)==denominator)
        qty+=1
        h.update(bytes([len(cmd)]))
        for w in cmd:h.update(bytes(w))
    check(used==set(universe) and qty==upper)
    return dict(n=n,upper=upper,attained=qty,restrictions=count,
        cases=count*qty,underpriced_rejected=checked,sha256=h.hexdigest())


def report():
    data=[]
    for n in range(2,10):
        g=inspect(n,relative(n),False)
        j=inspect(n,relative(n,True),False)
        z=inspect(n,common(n),True)
        check(g['upper']==j['upper']==3**(n-1) and z['upper']==g['upper']+1)
        if 3<=n<=5:
            blocks=lambda t:{frozenset(c) for c in t}
            check(blocks(relative(n))!=blocks(relative(n,True)))
        data.append(dict(relative=g,conditional=j,common=z))
    return data

if __name__=='__main__':print(json.dumps(report(),indent=1,sort_keys=True))
