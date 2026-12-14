"""Generate the small charged decoder file. Labels use two conditional
quarter turns, independent per-site products or direct parity. All
act on the same four-cell alphabet and published library.
"""
import hashlib,json
from functools import lru_cache
from itertools import product
from math import prod
from pathlib import Path

NAME={1:'joint',2:'product',3:'parity'}
SHAPES=(2,3,4)
STATES=(1,3,7,15,14,12,8,0,8,12,14,10,11,9,13,5,4,6,2,0)


def check(p):
    if not p:raise ValueError('label map')


def read(p):
    return json.loads(Path(p).read_bytes())


@lru_cache(None)
def positions(t):
    w=[2]*(4-t)+[3]*t
    return tuple(tuple(q//prod(w[:i])%w[i] for i in range(4)) for q in range(prod(w)))


def digits(data):
    return [x>>k&15 for x in data for k in (0,4)]


def phase(t,packed):
    """Multiply by conditional powers of i, represented exactly by a small group."""
    unit=[1,1j,-1,-1j]
    def pair(a,b,theta):
        return unit.index(unit[(a+2*b)%4]*unit[theta])
    u=digits(packed)
    v=positions(t)
    check(len(u)==len(v)+(len(v)&1) and not any(u[len(v):]))
    return bytes(pair(a,b,d%4)+4*pair(c,e,d//4) for (a,b,c,e),d in zip(v,u))


def parity(t):
    return bytes(sum((x%2)<<j for j,x in enumerate(z)) for z in positions(t))


def pack(x):
    check(len(x) in (36,54,81) and max(x)<16)
    return bytes(x[j]|((x[j+1] if j+1<len(x) else 0)<<4) for j in range(0,len(x),2))


def joint_parts():
    v=read('../phase_four/turns.json')
    d=read('../phase_four/classes.json')
    out=[]
    for t in SHAPES:
        turns=bytes.fromhex(v[str(t)]['turns'])
        check(phase(t,turns)==bytes(d[t-2]['code']))
        out.append(turns)
    return out


def all_products():
    entry=read('../phase_groups/physical.json')
    check(entry['eligible'] and len(entry['rows'])==15)
    trials=read('../phase_groups/enumeration.json')['profiles']
    out=[]
    for r,v in enumerate(entry['rows'],1):
        check(v['mask']==r and len(v['profiles'])==3)
        for t,rec in zip(SHAPES,v['profiles'],strict=True):
            path=Path('../phase_groups/all%d.bin'%t)
            x=path.read_bytes()
            n=len(positions(t))
            check(hashlib.sha256(x).hexdigest()==trials[t-2]['sha'] and
                  0<=rec<len(x)//(2*n+1))
            start=(2*n+1)*rec+n+1
            out.append(pack(x[start:start+n]))
    return out


def generate():
    frames=joint_parts()+all_products()
    raw=b''.join(frames)
    check(len(raw)==16*86)
    return raw


def obtain(data,arm,mask):
    check(type(mask)==int and type(arm)==int and mask in range(1,16) and arm in NAME and len(data)==16*86)
    if arm==3:return b''.join(parity(t) for t in SHAPES)
    cur=0 if arm==1 else mask*86
    result=bytearray()
    for t in SHAPES:
        k=(len(positions(t))+1)//2
        z=data[cur:cur+k]
        if arm==1:v=phase(t,z)
        else:
            n=len(positions(t))
            u=digits(z)
            check(not any(u[n:]))
            v=bytes(u[:n])
        result.extend(v)
        cur+=k
    check(len(result)==171)
    return bytes(result)


@lru_cache(None)
def paths(t):
    v=positions(t)
    steps=[]
    for x in v:
        moves=[]
        for j,y in enumerate(v):
            delta=[b-a for a,b in zip(x,y)]
            if any(abs(k)>1 for k in delta):continue
            inc=sum(1<<(i+4*(k<0)) for i,k in enumerate(delta) if k)
            moves.append((j,inc.bit_count(),inc))
        steps.append(moves)
    return steps


def shortest(colors):
    check(len(colors)==171)
    offsets,moves=[0],bytearray()
    cur=0
    for t in SHAPES:
        for choices in paths(t):
            nearest=[5]*16
            winners=[bytearray() for j in range(16)]
            for index,d,code in choices:
                label=colors[cur+index]
                if d<nearest[label]:
                    nearest[label]=d
                    winners[label].clear()
                if d==nearest[label]:winners[label].append(code)
            for e in winners:
                check(1<=len(e)<=16)
                moves.extend(e)
                offsets.append(len(moves))
        cur+=len(positions(t))
    check(len(moves)<65536 and len(offsets)==171*16+1)
    return offsets,bytes(moves)


if __name__=='__main__':
    raw=generate()
    maps={obtain(raw,arm,mask) for arm in NAME for mask in range(1,16)}
    for c in maps:shortest(c)
    with Path('decoder.bin').open('xb') as f:f.write(raw)
    print('Distinct label tables',len(maps),'bytes',len(raw),'sha',hashlib.sha256(raw).hexdigest())
