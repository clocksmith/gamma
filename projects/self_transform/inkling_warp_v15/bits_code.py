"""Two expert score levels or two levels plus an implicit zero. Exactly 496 bytes."""
from hashlib import sha256
from math import comb,fsum,sqrt
from itertools import accumulate
import struct
from half_code import rows,energy

MODES=('binary','sparse')
GAINS=('least','matched')
COUNT=30

def number(locations):
    idx=sorted(locations)
    if len(set(idx))!=COUNT or len(idx)!=COUNT or min(idx)<0 or max(idx)>=128:raise ValueError('support')
    return sum(comb(j,i) for i,j in enumerate(idx,1))


def positions(rank):
    if not 0<=rank<comb(128,COUNT):raise ValueError('address')
    records=[]
    j=127
    for i in range(COUNT,0,-1):
        while comb(j,i)>rank:j-=1
        rank-=comb(j,i)
        records.append(j)
        j-=1
    if rank:raise ValueError('remainder')
    return records[::-1]


def groups(xs,mode):
    order=sorted(range(128),key=lambda i:(xs[i],i))
    z=list(accumulate([0.]+[xs[i] for i in order]))
    if mode=='binary':
        # For a fixed cut in sorted order, two conditional means minimize squared error.
        def loss(k):return -(z[k]**2/k+(z[-1]-z[k])**2/(128-k))
        best=min(range(1,128),key=loss)
        return order[:best],order[best:]
    if mode!='sparse':raise ValueError('mode')
    # Zero has a fixed center. Optimal negative and positive groups occupy both tails.
    def score(k):
        hi=COUNT-k
        a=z[k]
        b=z[-1]-z[128-hi]
        if a>0 or b<0:return float('inf')
        return -((a*a/k if k else 0.)+(b*b/hi if hi else 0.))
    k=min(range(COUNT+1),key=score)
    return order[:k],order[128-COUNT+k:]


def words(x,mode,policy):
    a,b=groups(x,mode)
    l,r=(fsum(x[j] for j in v)/max(1,len(v)) for v in (a,b))
    mass=len(a)*l*l+len(b)*r*r
    if policy=='matched' and mass:
        scale=sqrt(energy([x])/mass)
        l*=scale
        r*=scale
    u,v=round(l*1024),round(r*1024)
    if not -2048<=u<=v<=2047:raise ValueError('level')
    ids=range(128) if mode=='binary' else sorted(a+b)
    signs=sum(1<<j for j,i in enumerate(ids) if i in b)
    mask=signs if mode=='binary' else (number(ids)<<COUNT)|signs
    return mask.to_bytes(16,'little')+((u&4095)+((v&4095)<<12)).to_bytes(3,'little')


def encode(src,mode,policy):
    h=struct.pack('<4sBBH',b'TB15',MODES.index(mode),GAINS.index(policy),24)
    h+=b''.join(words([1.5*z for z in y],mode,policy) for y in rows(src))
    return h+sha256(h).digest()


def decode(data):
    if len(data)!=496 or sha256(data[:-32]).digest()!=data[-32:]:raise ValueError('identity')
    tag,mode,policy,count=struct.unpack_from('<4sBBH',data)
    if tag!=b'TB15' or mode>1 or policy>1 or count!=24:raise ValueError('program')
    out=[]
    for ptr in range(8,8+24*19,19):
        mask=int.from_bytes(data[ptr:ptr+16],'little')
        ids=range(128) if not mode else positions(mask>>COUNT)
        h=int.from_bytes(data[ptr+16:ptr+19],'little')
        u,v=[(n-4096 if n>=2048 else n)/1024 for n in (h&4095,h>>12)]
        if u>v or mode and not u<=0<=v:raise ValueError('levels')
        row=[0.]*128
        for j,i in enumerate(ids):row[i]=(v if (mask>>j)&1 else u)
        out.append(row)
    return out,1.,1.
