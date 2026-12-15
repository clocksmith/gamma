"""Exact planar reachability for a fixed multiclass head. Python standard library."""
from itertools import combinations
from pathlib import Path
from hashlib import sha256
import json
import sys
import zlib

from span_replay import ROW, ROOT, N, check, decode, dot, labels, project
from span_report import verify

R2=48**2


def eliminate(rows):
    """Exact Fourier-Motzkin elimination. No Gram matrix or distance tests."""
    zero=[(p,r) for p,q,r in rows if q==0]
    lower=[v for v in rows if v[1]>0]
    upper=[v for v in rows if v[1]<0]
    for p,q,r in lower:
        for s,t,u in upper:
            zero.append((q*s-t*p,q*u-t*r))
    lo=hi=None
    for p,r in zero:
        if p==0 and r>0:
            return False
        if p>0 and (lo is None or r*lo[1]>p*lo[0]):
            lo=r,p
        if p<0 and (hi is None or -r*hi[1]<-p*hi[0]):
            hi=-r,-p
    return lo is None or hi is None or lo[0]*hi[1]<=hi[0]*lo[1]


def points(a,b,c,rows):
    yield 0,0,1
    for p,q,r in rows:
        x,y=c*p-b*q,a*q-b*p
        n=p*x+q*y
        if n>0:
            yield x*r,y*r,n
    for (p,q,r),(s,t,u) in combinations(rows,2):
        n=p*t-q*s
        if n:
            x,y=r*t-q*u,p*u-r*s
            yield (x,y,n) if n>0 else (-x,-y,-n)


def reach(a,b,c,rows):
    # 0 for an empty cell, 1 if only outside the disk, 2 for a disk hit.
    k=0
    for x,y,n in points(a,b,c,rows):
        if all(p*x+q*y>=r*n for p,q,r in rows):
            k=1
            if a*x*x+2*b*x*y+c*y*y<=R2*n*n:
                k=2
                break
    check((k>0)==eliminate(rows),'unbounded disagreement')
    return k


def solve(record,bias):
    a,b,c,P,Q=record
    check(len(P)==len(Q)==len(bias)==17 and a>0 and a*c>b*b,'rank')
    masks=[0]*4
    for t in range(17):
        rows=[(P[t]-P[j],Q[t]-Q[j],bias[j]-bias[t]) for j in range(17) if j!=t]
        weak=reach(a,b,c,rows)
        if not weak:
            continue
        firm=reach(a,b,c,[(p,q,r+1) for p,q,r in rows])
        check(0<=firm<=weak<=2,'bounds')
        for i,keep in enumerate([firm==2,weak==2,firm>0,weak>0]):
            if keep:
                masks[i]|=1<<t
    return masks


def package(records):
    return json.dumps(records,separators=(',',':'),sort_keys=True).encode()


def geometry(root,source):
    weights,bias=decode((ROOT/'tag01_forward.tag').read_bytes(),source['bias_shift'])
    path=root/'words01/forward.f32'
    h=sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):
            h.update(chunk)
        check(h.hexdigest()==source['activation_sha256'],'activation source')
        stats=[]
        for i in range(N):
            parts=[]
            for step in range(3):
                f.seek((step*5996+3855+i)*ROW.size)
                parts.append(project(ROW.unpack(f.read(ROW.size)),weights,bias))
            _,x,p=parts[0]
            _,y,q=parts[1]
            stats.append([dot(x,x),dot(x,y),dot(y,y),p,q,parts[2][0]])
    return stats


def masks(stats,source):
    check(len(stats)==N,'count')
    _,bias=decode((ROOT/'tag01_forward.tag').read_bytes(),source['bias_shift'])
    prior={r['index']:r for r in source['witnesses']}
    out=[]
    for i,item in enumerate(stats):
        a,b,c,P,Q,t=item
        check(all(type(k)==int for k in [a,b,c,t,*P,*Q]) and 0<=t<17,'format')
        values=solve(item[:5],bias)
        if i in prior:
            r=prior[i]
            D,E=[sum(n*(g[j]-g[t]) for j,n in r['mix']) for g in (P,Q)]
            check(r['gram']==[a,b,c,D,E] and t==r['t'],'old witness')
            check(values[1]&(1<<t)==0,'old exclusion')
        out.append(values)
    return out


def grade(stats,bits,root):
    # The label-bearing code is reached only once the geometry has been solved.
    docs=labels(root)
    actual=sum(docs,[])
    third=[row[-1] for row in stats]
    def scores(s):
        hits=list(s)
        it=iter(hits)
        whole=sum([next(it) for _ in d]==[True]*len(d) for d in docs)
        return [sum(hits),whole,sum(ok and a==b for ok,a,b in zip(hits,actual,third,strict=True))]
    natural=scores(a==b for a,b in zip(actual,third,strict=True))
    check(natural==[748,1,748],'third pass')
    grades=[scores(bool((1<<y)&b) for b,y in zip(part,actual,strict=True)) for part in zip(*bits)]
    return dict(geometry=sha256(package(stats)).hexdigest(),sets=sha256(package(bits)).hexdigest(),
                counts=grades,original=natural)


def source():
    from contextlib import redirect_stdout
    from io import StringIO
    r=json.loads((ROOT/'span01.json').read_bytes())
    with redirect_stdout(StringIO()):
        verify(r)
    return r


def run(root,out):
    r=source()
    data=geometry(root,r)
    bits=masks(data,r)
    stats=grade(data,bits,root)
    with (out/'cells.zlib').open('xb') as f:
        f.write(zlib.compress(package(data),9))
    with (out/'grade.json').open('xb') as f:
        f.write(package(stats)+b'\n')
    print(stats)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
