"""Selection-free fit primitives. All basis construction uses only fitting features."""
import math
import time

import torch as t
import torch.nn.functional as F

from bitcode import D, K

LAM = (.03,.3,3.,30.)
RATES = (.0003,.001,.003,.01)
RANKS = (4,8,15,16,64)
STEPS = 150


def capped(logits):
    return 30*t.tanh(logits/30)


def contrast(y):
    return F.one_hot(y,num_classes=K).double()-1./K


def train_vectors(h,y,rho):
    """Regularized least-squares classifier, with unpenalized bias."""
    center=h.double().mean(0)
    x=h.double()-center
    gram=x@x.T
    gram.diagonal().add_(rho*gram.diagonal().mean())
    d=(x.T@t.linalg.solve(gram,contrast(y))).T.contiguous()
    return center,d


def balance(a,b):
    """Round a one-constraint box relaxation. Optionally repair one bit per class."""
    # After orienting b >= 0, begin with all signs negative and sweep by decreasing a/|b|.
    # The boundary is the fractional coordinate of the continuous constrained solution.
    sign=t.where(b<0,-1.,1.).double()
    scaled=sign*a
    mass=b.abs()
    ratio=t.where(mass>0,scaled/mass.clamp_min(1e-300),
                  t.where(scaled>=0,math.inf,-math.inf).double())
    order=t.argsort(ratio,dim=1,descending=True,stable=True)
    weights=t.gather(mass,1,order)
    left=weights.cumsum(1)-weights
    half=mass.sum(1,keepdim=True)/2
    orientation=t.where(left+.5*weights<=half,1.,-1.).double()
    s=sign*orientation.gather(1,order.argsort(1))
    s=t.where(mass==0,t.where(a>=0,1.,-1.).double(),s)
    # The next local correction minimizes |intercept| among flips near the
    # boundary. Only sacrifice up to 1/1000 of the unbalanced projection.
    residual=(b*s).sum(1,keepdim=True)
    changed=(residual-2*b*s).abs()
    allowed=(2*a*s <= .001*a.abs().sum(1,keepdim=True))
    changed=t.where(allowed,changed,math.inf)
    value,col=changed.min(1)
    update=t.where(value<residual[:,0].abs())[0]
    s[update,col[update]]*=-1
    return s


def sign_bits(w,center,d,groups=D,adjust=True):
    # A group shares a flip, hence each original weight keeps its own magnitude.
    a=(w.double()*d)
    b=(w.double()*center)
    def pool(m):
        if groups==D:
            return m
        z=F.pad(m,(0,(-D)%groups))
        return z.view(K,-1,groups).sum(1)
    a,b=pool(a),pool(b)
    return (balance(a,b)<0 if adjust else a<0)


def regression(h,y,w,rho):
    """All reduced-rank ridge solutions for the response residual, largest singular subspace first."""
    x=h.double()
    target=12*contrast(y)-x@w.double().T
    gram=x@x.T
    # Scale by centered variation so that the large common feature can learn the intercept.
    gram.diagonal().add_(rho*((x-x.mean(0))**2).sum()/len(x))
    full=x.T@t.linalg.solve(gram,target)
    cov=target.T@(x@full)
    _,eig=t.linalg.eigh((cov+cov.T)*.5)
    v=eig.flip(1)
    # Optimal Frobenius rank constraint projects the regularized predictions onto v.
    a=(full@v).T
    norm=a.norm(dim=1).clamp_min(1e-24).sqrt()
    return (a/norm[:,None]).contiguous().float(),(v*norm).contiguous().float()


def optimize(h,y,w,r,lr,init=None):
    """Real two-factor training, every step sees all fitting requests and no assessment examples."""
    if init is None:
        rng=t.Generator().manual_seed(928231+r)
        a=t.randn((r,D),generator=rng)/math.sqrt(D)
        b=t.zeros(K,r)
    else:
        a,b=init[0][:r].clone(),init[1][:,:r].clone()
    base=h@w.T
    history=[]
    start=time.monotonic()
    with t.enable_grad():
        a.requires_grad_()
        b.requires_grad_()
        optimizer=t.optim.AdamW([a,b],lr=lr,weight_decay=.001,foreach=False)
        for i in range(STEPS+1):
            logits=capped(base+((h@a.T)@b.T))
            loss=F.cross_entropy(logits,y)
            if not math.isfinite(float(loss.detach())):
                raise ArithmeticError('nonfinite loss')
            if i%10==0:
                history.append([i,loss.detach().item(),(logits.argmax(1)==y).sum().item()])
            if i==STEPS:
                break
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.param_groups[0]['lr']=lr*(.1+.9*math.cos(i*math.pi/(2*STEPS))**2)
            optimizer.step()
            if time.monotonic()-start>300:
                raise TimeoutError('exceeded preregistered time')
    return a.detach(),b.detach(),history
