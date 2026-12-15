"""Exact score replay and cheap conservative prefix checks on the same traces."""
from hashlib import sha256
from time import perf_counter

import numpy as np

from compatible import need, rank
from witness import Proof, U, compress, constraints, encode, unpack_ids


class Margins:
    """Store each pair's lower bound rounded outward. Unchanged pairs pass."""
    def __init__(self,tables):
        parts=[]
        for l,(i,j,a,b) in enumerate(tables):
            d=np.full(128**2,np.inf)
            np.minimum.at(d,(128*i+j).ravel(),(a.astype('d')-b).ravel())
            z=np.where(np.isfinite(d))[0]
            g=np.nextafter(d[z].astype('f'),np.float32(-np.inf))
            parts.append(((z+l*128**2).astype('uint32'),g))
        z,self.g=map(np.concatenate,zip(*parts,strict=True))
        self.i,self.j=unpack_ids(z)
        self.size=z.nbytes+self.g.nbytes
        self.ram=self.i.nbytes+self.j.nbytes+self.g.nbytes

    def ok(self,bias,changed):
        b=bias.ravel().astype('d')
        bits=changed.ravel()
        i,j=self.i,self.j
        # An unchanged pair passed the original native comparison by construction.
        # A strict lower bound beyond both rounding errors is enough otherwise.
        return bool(np.all((~(bits[i]|bits[j])) | (self.g+(b[i]-b[j])>U+2.**-48)))


def timed(op,*args):
    start=perf_counter()
    ans=op(*args)
    return ans,perf_counter()-start


def fit(xs,ys,bias,key):
    def setup():
        for x,y,b in zip(xs,ys,bias,strict=True):
            need(np.array_equal(rank(x,b,8),y),'native parity')
        return [constraints(x,b,8) for x,b in zip(xs,bias,strict=True)]
    tables,base=timed(setup)
    def compact():
        data=encode([compress(t,l) for l,t in enumerate(tables)],key)
        p=Proof(data,key,sha256(data).digest())
        return p,len(data),sha256(data).hexdigest()
    (p,n,h),seconds=timed(compact)
    m,other=timed(Margins,tables)
    need(p.ok(bias),'base rejected')
    return p,m,dict(proof=h,bytes=n,checks=len(p.i),indexed=n+p.i.nbytes+p.j.nbytes,
        raw=sum(x.nbytes+y.nbytes for x,y in zip(xs,ys,strict=True)),
        margin=m.size,margin_indexed=m.ram,margin_pairs=len(m.g),setup=base,
        compress=seconds,margins=other,rows=sum(map(len,xs)))


def replay(xs,ys,bias):
    # Strong early exit at the first changed physical layer. Repeated visits
    # share the same bias. No new model pass or sorting after a rejection.
    for x,y,b in zip(xs,ys,bias,strict=True):
        if not np.array_equal(rank(x,b,8),y):
            return False
    return True


def probes(base,chosen,full,packing):
    """Sixteen programs. Decode the saved alternatives only after fitting."""
    def parse(p):
        need(len(p)==12740 and p[:4]==b'RB01' and sha256(p[:-32]).digest()==p[-32:]
             and p[4:36]==sha256(base.tobytes()).digest(),'packet')
        delta=np.frombuffer(p,'<u4',count=3072,offset=36).reshape(24,128)
        mask=np.unpackbits(np.frombuffer(p,'uint8',count=384,offset=12324)).reshape(24,128)
        return delta,mask.astype(bool)
    delta,mask=parse(chosen)
    other,every=parse(full)
    need(np.array_equal(delta,other) and np.array_equal(every,delta!=0),'library')
    x=np.arange(3072).reshape(24,128)%3
    a,b,c=[mask&(x==n) for n in range(3)]
    l,i,j=next((r['layer'],*r['conflicts'][0]) for r in packing if r['conflicts'])
    left,right=np.zeros_like(mask),np.zeros_like(mask)
    left[l,i]=right[l,j]=True
    tests={'base':np.zeros_like(mask),'A':a,'AB':a|b,'ABC':mask,'BC':b|c,'B':b,'C':c,
           'AC':a|c,'left':left,'right':right,'both':left|right,'all':every}
    w=base.view('uint32')
    out={k:delta*v for k,v in tests.items()}
    for name,alt in [('next',np.nextafter(base,np.float32(2))),
                     ('shift',base+np.float32(2.**-14)),('flat',np.zeros_like(base)),
                     ('mirror',-base)]:
        out[name]=w^alt.view('uint32')
    need(len(out)==16 and len({v.tobytes() for v in out.values()})==16,'family')
    for d in out.values():
        need(np.abs((w^d).view('f')).max()<=2,'out of range')
    return out

def fixtures():
    """Stress near ties, common offsets and strict order on small full shapes."""
    rng=np.random.default_rng(151717)
    n=accepted=margin=0
    for scale in (2.**-20,.625):
        arrays=[(rng.random((6,128),dtype='f')*np.float32(scale)) for _ in range(24)]
        biases=rng.uniform(0,scale,(24,128)).astype('f')
        reference=[rank(x,b,8) for x,b in zip(arrays,biases)]
        proof,control,_=fit(arrays,reference,biases,bytes(32))
        for _ in range(100):
            d=rng.choice([0.,2.**-24,2.**-19,.07])
            alt=biases+rng.uniform(-d,d,biases.shape).astype('f')
            alt+=np.float32(rng.choice([0.,.5,1.,-1.]))
            cert=proof.ok(alt)
            rival=control.ok(alt,alt!=biases)
            need(cert==replay(arrays,reference,alt) and (cert or not rival),'comparison')
            accepted+=cert
            margin+=rival
            n+=1
    return n,accepted,margin


if __name__=='__main__':
    print(fixtures())
