"""Tiny second-to-third-pass predictions, fitted on training states only."""
import struct
import itertools
from hashlib import sha256
import torch as t
from mask import check

NAMES=('once','twice','scalar','linear','groups','angle')
SHAPES=((),(),(2,),(1,2,4),(12,2,4),(7,2,4))
ANGLE=tuple(itertools.combinations(range(4),2))


def normalize(y):
    return y*t.rsqrt(y.square().mean(dim=-1,keepdim=True)+1e-6)


def gram(x):
    g=x@x.transpose(1,2)/x.size(-1)
    return t.stack([t.ones_like(g[:,0,0])]+[g[:,i,j] for i,j in ANGLE],dim=1)


def solve(h,r,n):
    return t.linalg.solve(h+1.e-4*n*t.eye(h.size(-1),dtype=h.dtype),r)


def fit(x,y,mode):
    """x,y contain normalized target-token states. Fit a residual over plain exit."""
    x,y=x.double(),y.double()
    n,d=x.size(0),x.size(2)
    diff=y-x[:,2:]
    if mode=='scalar':
        v=x[:,2:]-x[:,:2]
        return ((v*diff).sum((0,2))/(v.square().sum((0,2))+1.e-4*n*d)).float()
    if mode=='angle':
        f=gram(x)
        # Use small Gram matrices, without forming a tall design matrix.
        h=t.einsum('ni,nj,nab->iajb',f,f,x@x.mT).reshape(28,28)
        r=t.einsum('ni,nab->iab',f,x@diff.mT).reshape(28,2)
        return solve(h,r,n*d).reshape(7,4,2).mT.float()
    g=12 if mode=='groups' else 1
    design=x.reshape(n,4,g,d//g).permute(2,0,3,1).reshape(g,-1,4)
    z=diff.reshape(n,2,g,d//g).permute(2,0,3,1).reshape(g,-1,2)
    return solve(design.mT@design,design.mT@z,n*d//g).mT.float()


def predict(x,mode,p):
    if mode=='scalar':
        delta=p[None,:,None]*(x[:,2:]-x[:,:2])
    elif mode=='angle':
        weights=(gram(x)@p.reshape(7,8)).reshape(-1,2,4)
        delta=t.bmm(weights,x)
    else:
        n,d=x.size(0),x.size(-1)
        bank=x.reshape(n,4,len(p),d//len(p))
        delta=t.einsum('gij,njgd->nigd',p,bank).reshape(n,2,d)
    return x[:,2:]+delta


def encode(mode,p):
    i=NAMES.index(mode)
    a=struct.pack('<4sBBH',b'RP01',i,1,0)
    if i>=2:
        check(t.isfinite(p).all() and p.shape==SHAPES[i],'coefficients')
        a+=p.contiguous().numpy().astype('<f4').tobytes()
    check(len(a)+32+15944<=16384,'budget')
    return a+sha256(a).digest()


def decode(blob):
    key,i,v,z=struct.unpack('<4sBBH',blob[:8])
    check(key==b'RP01' and 0<=i<len(NAMES) and v==1 and z==0 and
          sha256(blob[:-32]).digest()==blob[-32:],'program')
    p=None if i<2 else t.frombuffer(bytearray(blob[8:-32]),dtype=t.float32).reshape(SHAPES[i])
    check(encode(NAMES[i],p)==blob,'encoding')
    return NAMES[i],p


def diagnostic(x,y,banks):
    baseline=(y-x[:,2:]).double().square().sum().item()
    def delta(z):
        return 1.-(y.double()-z.double()).square().sum().item()/baseline
    basis=t.linalg.qr(x.double().mT).Q
    oracle=delta((y.double()@basis)@basis.mT)
    scores={k:delta(predict(x,k,p)) for k,p in banks.items()}
    check(max(scores[k] for k in ('angle','scalar','linear'))<=oracle+1e-5,'span')
    return dict(error=baseline,oracle=oracle,scores=scores)
