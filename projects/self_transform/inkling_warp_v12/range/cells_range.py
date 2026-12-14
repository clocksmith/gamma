"""Enumerate the scalar domains without the rank/inverse-rank formulas of the kernel."""
from functools import lru_cache
from pathlib import Path
from fractions import Fraction as Q
import os,hashlib
import numpy as np
from enumerate_codes import SIGN,LIMIT,G,bits,real,need,interface

ROOT=Path(__file__).resolve().parent.parent
WORDS=np.concatenate([np.arange(16384,dtype='u4')<<16,(np.arange(16384,dtype='u4')<<16)|SIGN])


def choose(b):
    need(b in (1,3,7),'choice')
    os.environ['SMALL']=str(Path(os.environ['IMAGES'])/f'p{b}.so')


@lru_cache(maxsize=3)
def enum(b):
    p=1<<b
    f=G*p
    gap=[k for k in range(1,32768) if k%p and bits(k/f)&65535]
    exceptions=[int(u) for u in WORDS[:16384] if not (f*real(u)).is_integer()][::-1]
    table=dict(zip(exceptions,gap))
    table.update(dict(zip([SIGN]+[SIGN|u for u in exceptions],[-k for k in gap])))
    need(len(table)==2*len(exceptions)+1 and len(gap)>len(exceptions),'slots')
    mapping=np.zeros((65536,2),dtype='i8')
    reverse=np.zeros(65536,dtype='u4')
    for u in WORDS:
        k=table.get(int(u),int(f*real(u)))
        n=(k+p//2)//p
        mapping[u>>16]=[n,k-p*n]
    for u,k in table.items():reverse[32768+k]=u
    return table,mapping,reverse


def store(b,n,r):
    k=(n<<b)+r
    a=(k/(G<<b)).astype('f4').view('u4')
    small=abs(k)<32768
    got=enum(b)[2][32768+k[small]]
    a[small]=np.where(got,got,a[small])
    return a


def good(b,n,r):
    return (abs(n)<LIMIT)&((r==0)|(abs((n<<b)+r)<LIMIT))


def scalar(b):
    encode,render=interface()
    table,mapping,_=enum(b)
    p=1<<b
    fine=p*G
    bad=0
    complete=set()
    err=Q(0)
    for word in range(65536):
        u=word<<16
        flag,c=encode(u,3)
        if word&16384:
            need(flag==-1,'out of range')
            bad+=1
            continue
        expect=tuple(map(int,mapping[word]))
        need(flag==1 and c==expect and c not in complete and render(*c,3)==u,'round trip')
        complete.add(c)
        k=p*c[0]+c[1]
        err=max(err,abs(Q(k,fine)-Q(real(u))))
        if u in table:need(encode(bits(k/fine),3)[0]==-1,'reserved scalar')
    need(len(complete)==bad==32768,'domain')
    total=0
    ok=0
    half=0
    for edge in (-LIMIT,-LIMIT//p,0,LIMIT//p,LIMIT):
        for n in range(edge-3,edge+4):
            for r in range(-p//2-1,p//2+1):
                target=(-p//2<=r<p//2 and good(b,n,r))
                got=render(n,r,3)
                need((got is not None)==target,'cliff')
                if target:
                    need(encode(got,3)==(1,(n,r)),'half tie')
                    ok+=1
                    half+=int(r==-p//2)
                total+=1
    return dict(b=b,limit=LIMIT/fine,source=len(complete),swaps=len(table),displaced=max(abs(z) for z in table.values()),
          table_sha=hashlib.sha256(mapping.astype('<i8').tobytes()).hexdigest(),cliff=total,pass_cliff=ok,
          ties=half,worst_error=float(err),nonzero_center=max(int(abs(n)) for n,r in complete if r))


def bounds():
    # Exact inequalities. This extension also allows a change of partners.
    d=16384
    cs=[]
    for turn in range(-128,128):
        a=Q(turn,1024)
        ideal=2*a/(1+a*a)
        b=Q(round(ideal*d),d)
        need(abs(ideal*d)%1!=Q(1,2),'tie in coefficient bound')
        cs.append((abs(1-a*b),max(abs(b),abs(2*a-a*a*b))))
    diag=max(v[0] for v in cs)
    cross=max(v[1] for v in cs)
    need(diag<=1 and cross<=Q(1,4),'phase factors')
    # A general (nonrotational) triple also has bounded coefficients.
    ad=Q(65,64)
    ac=Q(129,512)
    need(1+Q(1,8)**2==ad and Q(2,8)+Q(1,8)**3==ac,'independent shears')
    noise=(1+(1+Q(1,8))+(1+Q(1,8))*(1+Q(1,4)))/2
    need(noise<2,'nearest rounding')
    wave=max(abs(int(s)) for s in (ROOT/'lifts/cycle.inc').read_text().split(',') if s.strip())
    need(wave==d,'table bound')
    shift=(2+128*256+127*32*128)/Q(G)
    increments=[]
    for a,c in [(diag,cross),(ad,ac)]:
        z=Q(19,32)
        t=Q(1,512)
        path=[]
        for j in range(3):
            z,t=(a+c)*z+shift,a*t+c*z+shift
            path.append([float(z),float(t)])
            need(z<2 and t+Q(1,2*G)<1,'guarantee')
            if j==0:need(t+Q(1,2*G)<Q(1,4),'three-bit first step')
        increments.append(dict(diagonal=float(a),cross=float(c),steps=path))
    return dict(increment=float(shift),bounds=increments)
