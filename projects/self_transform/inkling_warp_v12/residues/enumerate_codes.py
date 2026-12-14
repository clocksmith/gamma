"""Enumerate raw addresses without using the C rank formulas."""
from __future__ import annotations
from fractions import Fraction
import math,struct,ctypes as c,json,os,sys

G=1<<23
F=1<<30
SIGN=1<<31
LIMIT=1<<24

def need(q,s):
    if not q:raise ValueError(s)


def bits(x):
    return struct.unpack('<I',struct.pack('<f',x))[0]


def real(u):
    return struct.unpack('<f',struct.pack('<I',u))[0]


def enumeration():
    pool=[i for i in range(1,16384) if bits(i/F)&65535]
    lost=[b<<16 for b in range(1,16384) if not (real(b<<16)*F).is_integer()]
    need((len(pool),len(lost))==(15360,13184),'counts')
    return pool,lost


def assign(mode):
    pool,lost=enumeration()
    if mode==3:lost=lost[::-1]
    pos=dict(zip(lost,pool))
    neg=dict(zip([SIGN]+[b|SIGN for b in lost],[-i for i in pool]))
    return {**pos,**neg}


def ideal(u,mode,enc):
    x=real(u)
    if not math.isfinite(x):return -1,None
    if abs(x)>=2:return (-1 if mode>=2 else 0),None
    if u!=SIGN and (x*G).is_integer():return 1,(int(x*G),0)
    if not mode:return 0,None
    if u in enc:z=enc[u]
    elif u!=SIGN and (x*F).is_integer() and abs(x*F)<LIMIT:z=int(x*F)
    else:return (0 if mode==1 else -1),None
    n,r=divmod(z+64,128)
    return 1,(n,r-64)


def interface():
    lib=c.CDLL(os.environ['SMALL'])
    num=c.c_int32
    out=c.c_uint32
    lib.scalar_in.argtypes=[out,num,c.POINTER(num),c.POINTER(num)]
    lib.scalar_out.argtypes=[num,num,num,c.POINTER(out)]
    def encode(u,m):
        a,b=num(),num()
        flag=lib.scalar_in(u,m,c.byref(a),c.byref(b))
        return flag,(a.value,b.value) if flag>0 else None
    def decode(n,r,m):
        u=out()
        status=lib.scalar_out(n,r,m,c.byref(u))
        return u.value if status==0 else None
    return encode,decode


def check(mode,encode,decode):
    dest=set()
    slots=assign(mode) if mode>1 else {}
    inverse={k:u for u,k in slots.items()}
    flags={-1:0,0:0,1:0}
    for b in range(1<<16):
        u=b<<16
        expect=ideal(u,mode,slots)
        if encode is None:status,key=expect
        else:
            status,key=encode(u,mode)
            need((status,key)==expect,f'raw {b:04x} in mode {mode}: {status,key} vs {expect}')
        flags[status]+=1
        if status!=1:continue
        need(key not in dest and -64<=key[1]<64,'collision')
        dest.add(key)
        if decode is not None:need(decode(*key,mode)==u,'failed return')
    if mode>=2:
        need(len(dest)==32768 and flags[0]==0 and len(slots)==26369 and len(slots)==len(inverse),'domain')
        if encode is not None:
            for u,k in slots.items():
                need(encode(bits(k/F),mode)[0]==-1,'reserved word wrongly accepted')
            for n in (-131071,-3,-2,-1,0,1,2,3,131071):
                for r in range(-64,64):
                    k=128*n+r
                    word=decode(n,r,mode)
                    need(word==inverse.get(k,bits(k/F)) and encode(word,mode)==(1,(n,r)),'integer point')
            for n,r in ((1<<17,1),(-(1<<17),-1),(1<<24,0),(-(1<<24),0),(1,64),(0,-65)):
                need(decode(n,r,mode) is None,'boundary')
            need(decode(1<<17,0,mode)==bits(1/64),'coarse endpoint')
    return dict(invalid=flags[-1],skipped=flags[0],accepted=flags[1])


def bound():
    pool,lost=enumeration()
    source=[Fraction(*real(u).as_integer_ratio())*F for u in lost]
    need(max(source)==Fraction(255,2) and max(b-a for a,b in zip(source,source[1:]))<=1,'gaps')
    lower=pool[len(source)]-max(source)
    ordered=max(abs(k-Fraction(*real(u).as_integer_ratio())*F) for u,k in assign(2).items())
    rev=max(abs(k-Fraction(*real(u).as_integer_ratio())*F) for u,k in assign(3).items())
    need(ordered==lower and ordered<rev<ordered*Fraction(101,100),'optimality')
    return dict(max_slot=pool[len(source)],ordered_fine_ticks=str(ordered),reverse_fine_ticks=str(rev),
                ratio=float(rev/ordered),worst_in_weight_units=float(rev/F),
                positive=len(source),negative=len(source)+1,available=len(pool))


if __name__=='__main__':
    functions=interface() if sys.argv[1:]==['--native'] else (None,None)
    print(json.dumps(dict(domain=[check(m,*functions) for m in range(4)],bound=bound()),sort_keys=True,indent=1))
