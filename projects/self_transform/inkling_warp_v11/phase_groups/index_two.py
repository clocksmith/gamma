"""Build every group of order 16 from automorphisms and coset squares.
Table tuples use zero for the identity. We do not use the number of
known groups as a stopping condition.
"""
from collections import Counter
from functools import lru_cache
from itertools import permutations,product
import json
import cross_group as cg

def need(p):
    if not p:raise ValueError('table or extension')

def validate(g):
    domain=tuple(range(len(g)))
    need(g[0]==domain)
    for j,row in enumerate(g):
        need(row[0]==j and tuple(sorted(row))==domain)
    for x,y,z in product(domain,repeat=3):
        need(g[g[x][y]][z]==g[x][g[y][z]])

def is_map(g,f,a):
    return (len(a)==len(g)==len(f) and sorted(a)==list(range(len(g))) and
            all(a[g[x][y]]==f[a[x]][a[y]] for x in range(len(g)) for y in range(len(g))))

@lru_cache(None)
def types(g):
    def one(x):
        y=x
        order=1
        while y:
            y=g[x][y];order+=1
            need(order<=len(g))
        return order,sum(r[x]==g[x][z] for z,r in enumerate(g)),sum(r[z]==x for z,r in enumerate(g))
    return tuple(one(k) for k in range(len(g)))

def match(left,right):
    # Exhaust all isomorphisms until one is found. When adding a
    # generator, close the proposed graph under the group operation.
    x,y=types(left),types(right)
    if sorted(x)!=sorted(y):return None
    n=len(x)
    options=[tuple(j for j,w in enumerate(y) if w==v) for v in x]
    def visit(given):
        if len(given)==n:
            a=tuple(given[j] for j in range(n))
            need(is_map(left,right,a))
            return a
        i=min((p for p in range(n) if p not in given),key=lambda k:len(options[k]))
        for j in options[i]:
            if j in given.values():continue
            m=given.copy()
            todo=[(i,j)]
            while todo:
                s,t=todo.pop()
                if s in m:
                    if m[s]!=t:break
                    continue
                if x[s]!=y[t] or t in m.values():break
                m[s]=t
                for u,v in m.items():
                    todo.extend(((left[s][u],right[t][v]),(left[u][s],right[v][t])))
            else:
                found=visit(m)
                if found:return found
    return visit({0:0})

def extensions(h):
    n=len(h)
    for a in permutations(range(1,n)):
        a=(0,)+a
        if not is_map(h,h,a):continue
        for b in range(n):
            if a[b]!=b or not all(h[a[a[x]]][b]==h[b][x] for x in range(n)):continue
            def combine(i,j):
                q,x=divmod(i,n)
                r,y=divmod(j,n)
                v=h[x][a[y] if q else y]
                if q and r:v=h[v][b]
                return (q^r)*n+v
            g=tuple(tuple(combine(i,j) for j in range(2*n)) for i in range(2*n))
            yield a,b,g

def encode(g):
    return ''.join(bytes(row).hex() for row in g)

def generation(small,first):
    reps=list(first)
    records=[]
    for k,h in enumerate(small):
        for a,b,g in extensions(h):
            validate(g)
            for j,f in enumerate(reps):
                p=match(g,f)
                if p:break
            else:
                j=len(reps)
                reps.append(g)
                p=tuple(range(len(g)))
            need(is_map(g,reps[j],p))
            records.append([k,bytes(a).hex(),b,j,bytes(p).hex()])
    need(set(r[3] for r in records)==set(range(len(reps))))
    for i,g in enumerate(reps):
        validate(g)
        for f in reps[:i]:need(match(g,f) is None)
    return reps,records

def catalogue():
    reps=[((0,),)]
    answer=[]
    for n in [2,4,8,16]:
        old=[cg.group(k) for k in range(6)] if n==16 else []
        reps,records=generation(reps,old)
        answer.append(dict(order=n,tables=[encode(g) for g in reps],from_parent=records,
               shapes=[dict(center=sum(t[1]==n for t in types(g)),orders=dict(Counter(v[0] for v in types(g)))) for g in reps]))
    need(len(reps)==14)
    return answer

if __name__=='__main__':
    print(json.dumps(catalogue(),sort_keys=True,separators=(',',':')))
