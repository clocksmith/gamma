"""Artificial full-size byte fixtures. These outputs are unrelated to Inkling quality or timing."""
import hashlib,struct,json
from unittest.mock import patch
from types import SimpleNamespace
import torch as t
import lattice as L

def truth(s):
    r=t.arange(L.H,dtype=t.int32)[:,None]
    col=(t.arange(L.W,dtype=t.int32)*13)[None,:]
    codes=(r*71+col+113*s)%4001-2000
    codes[:,0]=16384
    scale=t.full((L.H,1),2.**(-15-(s==17)))
    return codes.short(),scale
def data():
    def vector(n,offset):
        return (((t.arange(n)*127+offset)%733)-366).double()/64
    return [L.walsh_packet({s:vector(L.coefficients(size),s*19) for s in L.SITES},size) for size in L.SIZES]
def rank():
    def factors(m,n):
        return ((t.arange(m*n,dtype=t.float32).view(m,n)*7)%53-26)/256
    return L.rank_packet({s:(factors(L.R,L.W),factors(L.H,L.R)) for s in L.SITES},
                         {s:truth(s)[1] for s in L.SITES})
def oracle(p,s,r,c):
    """Recompute one update without a butterfly, tensor ranks or the program decoder."""
    def nearest(n,bits):
        return (1 if n>=0 else -1)*((abs(n)+(1<<(bits-1)))>>bits)
    if p[:4]==b'WH01':
        length=(len(p)-64)//4
        weights=struct.unpack_from('<'+'h'*length,p,32+2*length*L.SITES.index(s))
        raw=hashlib.shake_256(b'WH01'+p[16:24]+bytes([s])).digest(24*L.N+L.H+L.W)
        def perm(i):
            keys=struct.unpack_from('<'+'q'*L.N,raw,i*8*L.N)
            return sorted(range(L.N),key=keys.__getitem__)
        key=perm(0)[r]^perm(1)[c]
        sign=1-2*((raw[24*L.N+r]^raw[24*L.N+L.H+c])&1)
        total=sum(w*(1-2*((key&k).bit_count()%2)) for w,k in zip(weights,perm(2)))
        return sign*nearest(total,6)
    a=32+L.SITES.index(s)*L.R*(4+L.H+L.W)
    mult=struct.unpack_from('<iiii',p,a)
    return nearest(sum(m*struct.unpack_from('<b',p,a+16+4*r+j)[0]*
                       struct.unpack_from('<b',p,a+16+4*L.H+L.W*j+c)[0]
                       for j,m in enumerate(mult)),22)
def run():
    t.set_num_threads(1)
    roots=[]
    m=SimpleNamespace(layers={})
    for s in L.SITES:
        q,v=truth(s)
        roots.append(L.sha(q,v))
        m.layers[s]={L.WEIGHT:q*v}
    del q,v
    with patch.object(L,'Q16',tuple(roots)):
        state=L.State(m)
    packets=(*data(),rank())
    checks=0
    for p in packets:
        for s,field in L.decode(p).items():
            for r,c in [(0,0),(63,71),(67,1195),(1723,2122),(L.H-1,L.W-1)]:
                assert int(field.section(r,r+1)[0,c])==oracle(p,s,r,c)
                checks+=1
    records={}
    chain=[]
    present=set()
    for op in (1,2,3,4,-1,-2,-3,-4,4,3,2,1,-4,-3,-2,-1):
        p=packets[abs(op)-1]
        if op>0:
            state.change(add=p)
            present.add(op)
        else:
            state.change(remove=p)
            present.remove(-op)
        dst=state.roots()
        key=''.join(map(str,sorted(present))) or 'base'
        assert records.setdefault(key,dst)==dst
        assert (dst==tuple(roots))== (not present)
        chain.append(key)
    return dict(scope='synthetic_integer_test',shape=[L.H,L.W],active_sites=list(L.SITES),
                packet_sizes=list(map(len,packets)),packet_sha=list(map(L.sha,packets)),
                independent_scalar_checks=checks,chain=chain,roots=records)
if __name__=='__main__':print(json.dumps(run(),indent=2))
