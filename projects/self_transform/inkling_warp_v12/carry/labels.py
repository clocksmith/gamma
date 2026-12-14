"""Independent enumeration, plus the small C interface. Only the test sees the lookup tables."""
import ctypes as ct
import os
import json
import hashlib
from pathlib import Path
from functools import lru_cache
import numpy as np
from enumerate_codes import G, SIGN, LIMIT, bits, need, real
from cells_range import WORDS, bounds
import program12
import group_ops as gs

HOME=Path(__file__).resolve().parent
DIMS=(0,1,3,7)
PREV={1:0,3:1,7:3}
LIVE=WORDS[(WORDS&0x7fffffff)<=bits(19/32)]


@lru_cache(maxsize=1)
def api():
    f=ct.CDLL(os.environ['CARRY'])
    I,P,U=ct.c_int,ct.c_void_p,ct.c_uint32
    f.scalar_map.argtypes=[U,I,P,P,P,P]
    f.scalar_unmap.argtypes=[U,P]
    f.carry.argtypes=[P,I,ct.POINTER(program12._Op),I,P,I,I,I,P]
    f.check_active.argtypes=[U,P,P,P]
    return f


def native(u):
    if int(u)==SIGN:return -1
    x=real(int(u))*G
    return next((b for b in DIMS if (x*(1<<b)).is_integer()),-1)


@lru_cache(maxsize=1)
def labels():
    """Explicit source enumerator. No closed forms, no inverse search."""
    table=np.zeros((8,65536,2),dtype='i8')
    tag=np.full(65536,-2,dtype='i1')
    for x in WORDS:
        u=int(x)
        b=native(u)
        tag[u>>16]=7 if b<0 else b
        if b==0:table[0,u>>16,0]=int(real(u)*G)
    for b in (1,3,7):
        p=1<<b
        q=p>>PREV[b]
        spares=[k for k in range(1,32768) if k%q and bits(k/(p*G))&65535]
        for sign in (0,SIGN):
            population=sorted([int(x) for x in WORDS if int(x)&SIGN==sign and tag[int(x)>>16]!=0],reverse=True)
            if sign:population=[SIGN]+population[:-1]
            i=0
            for u in population:
                if native(u)==b:k=int(real(u)*G*p)
                else:
                    k=(-1 if sign else 1)*spares[i]
                    i+=1
                n=(k+p//2)//p
                need(k%q!=0 and abs(n)<G//512,'source tag')
                table[b,u>>16]=n,k-p*n
            need(i<len(spares),'free ticks')
    return tag,table


def rendered(n,r,b):
    code=n*(1<<b.astype('i8'))+r
    exact=code.astype('f8')/(G*(1<<b.astype('i8')))
    words=exact.astype('f4')
    need(np.array_equal(words,exact),'FP32 representability')
    return words.view('u4')


def scalar():
    tag,table=labels()
    f=api()
    verified={str(i):0 for i in DIMS}
    max_center={i:0 for i in PREV}
    codes={}
    denied=0
    nonzero=0
    signed=0
    adaptive=set()
    target=ct.c_uint32()
    z=ct.c_uint32()
    n,r,b=[ct.c_int() for _ in range(3)]
    refs=list(map(ct.byref,(n,r,b,z)))
    for word in range(65536):
        u=word<<16
        natural=int(tag[word])
        for desired in (-1,0,1,3,7):
            flag=f.scalar_map(u,desired,*refs)
            kind=natural if desired==-1 else desired
            if natural<0 or (kind==0)!=(natural==0):
                need(not flag,'invalid class')
                denied+=1
                continue
            p=1<<kind
            code=table[kind,word]
            need(flag==1 and (n.value,r.value,b.value)==(*code,kind),'mapping')
            location=int(code[0]*p+code[1])
            need(z.value==bits(location/(p*G)) and real(z.value)==location/(p*G),'exact store')
            need(f.scalar_unmap(z.value,ct.byref(target)) and target.value==u,'inverse')
            if desired==-1:
                adaptive.add(z.value)
                continue
            need(z.value not in codes,'duplicate address')
            codes[z.value]=u
            verified[str(kind)]+=1
            if kind:
                nonzero+=1
                max_center[kind]=max(max_center[kind],abs(n.value))
                signed+=int(u==SIGN)
    need(len(adaptive)==32768 and signed==3,'negative zero')
    # Check the cliffs, ties and changes of sign on both sides of each width.
    on=off=half=0
    for width in (1,3,7):
        p=1<<width
        for center in (-LIMIT//p,-1,0,1,LIMIT//p):
            for k in range(p*center-2*p,p*center+2*p+1):
                if k%(p>>PREV[width])==0 or abs(k)>=LIMIT:continue
                fword=bits(k/(G*p))
                need(f.check_active(fword,*refs[:3]),'lost code')
                need(b.value==width and n.value==(k+p//2)//p and r.value==k-n.value*p,'decoded tag')
                half+=int(r.value==-p//2)
                on+=1
                if (fword&65535)==0:
                    need(f.scalar_unmap(fword,ct.byref(target)) and target.value==fword,'native spelling')
    for u in (SIGN,1,0x7fffff,0x80800000,0x7f800000,0xff800000,0x7fc00000,bits(2.),bits(-2.),bits(2.**-31)):
        need(not f.check_active(u,*refs[:3]),'invalid active')
        off+=1
    need(half>0 and max(max_center.values())<G//512,'domain')
    return dict(enumerated=65536,eligible=len(WORDS),within_bound=len(LIVE),
        encoded=verified,rejected=denied,reassigned_or_fractional=nonzero,
        max_nonzero_center=max_center,tagged_zero=signed,unique_images=len(codes),
        edges=on,invalid=off,negative_half_ties=half,lookup=hashlib.sha256(table.astype('<i8').tobytes()).hexdigest(),
        certificate=bounds())


if __name__=='__main__':
    print(json.dumps(scalar(),sort_keys=True,allow_nan=False))
