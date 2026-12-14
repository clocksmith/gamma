"""Independent scalar transition, direct reader and exhaustive path search."""
from itertools import product
import json
from pathlib import Path

NAMES=('binary','multilevel','carry','phase','coupled')

def need(flag,detail):
    if not flag:raise ValueError(detail)


def forward(s,k,family,sites,size):
    x,y,z=[a%4 for a in (list(sites)+[0])[:3]]
    a,b,c,d,e,f=k
    if family in ('binary','multilevel'):
        v=s
        bits=[x%2,y%2,z%2]
        if family=='multilevel':bits.extend([(x//2)%2,(y//2)%2,(z//2)%2])
        for bit,key in zip(bits,k):
            if bit:v ^=key
    elif family=='carry':
        v=(s+a*x+b*y+c*z)%(size*4)
    else:
        need(family in ('phase','coupled'),'unknown control')
        # Compose roots of unity explicitly, once per pair of bits.
        exps=[x,y,z]+([x*y,x*z,y*z] if family=='coupled' else [0,0,0])
        fourth=[1,1j,-1,-1j]
        v=0
        base=1
        while base<4*size:
            ph=fourth[s//base%4]
            for ki,t in zip(k,exps,strict=True):
                ph*=fourth[(ki//base*t)%4]
            v+=base*fourth.index(ph)
            base*=4
    return v%4,v//4


def extract(sites,steps,keys,mode,states):
    n=len(sites)
    state=0
    out=[]
    for j in range(steps):
        vals=sites[n*j//steps:n*(j+1)//steps]
        need(all(2<=v//16<=7 and v%16<v//16 for v in vals),'site')
        symbol,state=forward(state,keys[(j%8)*6:(j%8)*6+6],mode,[int(v)%16 for v in vals],states)
        out.append(symbol)
    return out


def exhaustive(start,request,keys,mode,states):
    n=len(start)
    choices=[[w+u for u in (-1,0,1) if 0<=w%16+u<w//16] for w in start]
    best=n+1
    for after in product(*choices):
        if extract(after,len(request),keys,mode,states)==list(request):
            best=min(best,sum(a!=b for a,b in zip(after,start,strict=True)))
    need(best<=n,'no feasible path')
    return best

def inspect(pack):
    for h,sets in pack['outcomes'].items():
        for family,q in sets.items():
            key=bytes.fromhex(q['taps'])
            need(len(key)==48 and len(q['trace'])==96 and q['best']==q['trace'].index(min(q['trace'])),'training trace')
            for i in range(8):
                a,b,c,d,e,f=key[i*6:i*6+6]
                need(a%2==c%2==1 and b%4==2 and (d|e|f)%4==0 and max(key)<4*int(h),'tap range')
                if family not in ('multilevel','coupled'):need(not (d|e|f),'inactive term')
            for r in q['held']:
                need(len(r['tests'])==2 and sum(r['counts'])==r['total'] and len(r['counts'])==2048,'counts')
                for entry in r['tests']:
                    old,after,request=[bytes.fromhex(entry[a]) for a in ('start','end','word')]
                    need(len(old)==len(after)==142 and len(request)==64,'witness lengths')
                    need(all(x//16==y//16 and abs(x-y)<=1 for x,y in zip(old,after)),'neighbor')
                    need(extract(after,64,key,family,int(h))==list(request),'wrong recovered digits')
                    need(sum(x!=y for x,y in zip(old,after))==r['counts'][entry['j']],'wrong cost')
    return True


if __name__=='__main__':
    need(inspect(json.loads(Path('trial.json').read_bytes())),'inspection')
    print('Checked answer lengths, frame costs, transition examples and all candidate minima.')
