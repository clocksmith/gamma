"""Small recurrent dependency fixture. No Inkling or evaluation examples."""
import hashlib, json
import torch as t

def unit(x):
    n=x.norm(dim=1,keepdim=True)
    assert (n>0).all()
    return x/n
def digest(xs):
    h=hashlib.sha256()
    for v in xs:h.update(v.detach().contiguous().numpy().tobytes())
    return h.hexdigest()
def rounded(x):
    return (x+.5).floor().long()
def forward(x,weights,blocked):
    h=x
    taps=[[],[]]
    for i in [0,0,0,1]:
        k=(h@K[i]).tanh()
        # No read of weights or scale in this branch. A masked product
        # differentiated with respect to its upstream value gives zero.
        y=t.zeros_like(h,requires_grad=True) if blocked else k@weights[i].T
        taps[i].append((k,y))
        h=(h+.6*y).tanh()
    return h@readout,taps
def factors(x,q,blocked=True):
    weights=None if blocked else [(v*s).requires_grad_() for v,s in zip(q,scales)]
    margin,taps=forward(x,weights,blocked)
    outs=[y for site in taps for k,y in site]
    grads=iter(t.autograd.grad(margin.sum(),outs))
    result=[]
    for site in taps:
        k=sum(a.detach() for a,b in site)/len(site)
        g=sum(next(grads) for _ in site)/len(site)
        d=unit(t.cat([(k[::2]-k[1::2])[:3],k.mean(0,keepdim=True)]))
        u=unit(g[::2]+g[1::2])
        result.extend([rounded(8192*u.T),rounded(8192*d)])
    return result
def change(x,q,core):
    u,d,v,e=factors(x,q)
    # Q13 times signed core in code units times Q13. Round once, ties toward +infinity.
    # Absolute accumulator bound: 16 * 8192^2 * 32768 < 2^46.
    return [((a@b@c+(1<<25))>>26) for a,b,c in [(u,core[0],d),(v,core[1],e)]]
def move(q,program,sign):
    x,core=program
    ds=change(x,q,core)
    for w,d in zip(q,ds):
        v=w.long()+sign*d
        if int(v.min()) < -32768 or int(v.max()) > 32767:raise OverflowError
    for w,d in zip(q,ds):
        w.copy_(w.long()+sign*d)
def deriv(q,x):
    u,d,v,e=[a.double()/8192 for a in factors(x,q)]
    def objective(c):
        w=[(m+a@b@z)*s for m,s,a,b,z in zip(q,scales,[u,v],c,[d,e])]
        return forward(x,w,False)[0].square().mean()
    c=t.zeros(2,4,4,requires_grad=True)
    g=t.autograd.grad(objective(c),c)[0]
    assert all(a.norm()>0 for a in g)
    errors=[]
    for v0 in t.eye(32).reshape(32,2,4,4):
        fd=(objective(v0*.01)-objective(-v0*.01))/.02
        errors.append(float(abs(fd-(g*v0).sum())))
    assert max(errors)<1e-6
    return max(errors)
def run():
    global K,scales,readout
    t.set_default_dtype(t.float64)
    t.manual_seed(73)
    t.set_num_threads(1)
    K=t.randn(2,12,16)/4
    scales=[(.5+t.rand(12,1))/8192 for i in range(2)]
    readout=t.randn(12)
    def initial():
        g=t.Generator().manual_seed(12345)
        return [t.randint(-3500,3500,(12,16),generator=g,dtype=t.int16) for _ in range(2)]
    programs={name:(t.randn(8,12),t.randint(-200,201,(2,4,4))) for name in 'ABC'}
    q=initial()
    x=programs['A'][0]
    err=deriv(q,x)
    def roots(blocked=True):
        return [digest(factors(z,q,blocked)) for z,c in programs.values()]
    baseline,control=roots(),roots(False)
    def oracle(names):
        r=initial()
        for i in names:
            ds=change(programs[i][0],r,programs[i][1])
            r=[(m.long()+d).short() for m,d in zip(r,ds)]
        return digest(r+scales)
    hashes=[digest(q+scales)]
    for p,s,keep in [('A',1,'A'),('B',1,'AB'),('C',1,'ABC'),('A',-1,'BC'),('B',-1,'C'),('C',-1,'')]:
        prior=[digest([m]) for m in q]
        move(q,programs[p],s)
        assert all(digest([m])!=h for m,h in zip(q,prior))
        hashes.append(digest(q+scales))
        assert hashes[-1]==oracle(keep) and roots()==baseline
        if keep:assert control!=roots(False)
    assert hashes[0]==hashes[-1]
    delta=change(x,q,programs['A'][1])[1]
    q[1][delta>0]=32767
    assert (delta>0).any()
    before=digest(q)
    try:move(q,programs['A'],1)
    except OverflowError:assert digest(q)==before
    else:raise AssertionError
    print(json.dumps(dict(steps=6,slots=2,invariant=True,overflow_rejected=True,
                          cpu_hashes=hashes,max_gradient_error=err),indent=2))
if __name__=='__main__':run()
