"""No weight fitting. Test the real prefix cache independently of Gate 0."""
import time,math,json
from run import model,initialize,t,Paths,emit,encode,train
from screen import set_precision,weight
from recurrent.cache import install,storage_bytes

def compare(x,ref):
    t.testing.assert_close(x,ref,rtol=1e-5,atol=1.e-6)
    return float((x-ref).abs().max())
def check():
    m=initialize()
    set_precision(m,'fp16')
    set_precision(m,'q16')
    v=train['intake'][:2]
    p=Paths([encode('intake',r['flags'],0) for r in v])
    signs=t.tensor([1 if r['gold']=='YES' else -1 for r in v])
    w={i:m.layers[i][weight].requires_grad_() for i in (17,23)}
    def run(label,params=None):
        t0=time.monotonic()
        ms=p.margins(m,[params] if params else [])
        obj=t.nn.functional.softplus(-signs*ms).mean()
        t1=time.monotonic()
        obj.backward()
        t2=time.monotonic()
        a=ms.detach()
        grads={i:v.grad for i,v in w.items()}
        for value in w.values():value.grad=None
        if params:
            for i,(u,v) in params.items():
                grads[str(i)+'A']=u.grad
                grads[str(i)+'B']=v.grad
                u.grad=v.grad=None
        emit(label,forward=t1-t0,backward=t2-t1,nodes=len(p.ids),margins=a.tolist(),
             norms={str(i):float(g.norm()) for i,g in grads.items()})
        return a,grads
    def equal(tag,observed,reference):
        a,g=observed
        b,h=reference
        diff=float((a-b).abs().max())
        assert diff<=1.e-5 and t.equal(a>0,b>0)
        assert set(g)==set(h)
        emit(tag,max_margin_gap=diff,max_gradient_gap={str(i):compare(g[i],h[i]) for i in g})
    original=run('original')
    m.__class__=install(model)
    m._save_prefix=True
    m._taps=[]
    observed=run('capture')
    equal('capture_check',observed,original)
    prefix=m._capture
    assert [i for i,k,y in m._taps]==[17,17,17,23]
    pieces=[y.grad.T@k for i,k,y in m._taps]
    for est,g in [(sum(pieces[:3]),original[1][17]),(pieces[3],original[1][23])]:
        t.testing.assert_close(est,g,atol=1e-5,rtol=2e-4)
    pieces=[g.double() for g in pieces]
    emit('derivatives',cache_bytes=storage_bytes(prefix),adjoints=[float(y.grad.norm()) for i,k,y in m._taps],
         gradient_terms=[float(x.norm()) for x in pieces],shared=float(sum(pieces[:3]).norm()),
         cosine=[[float((a*b).sum()/(a.norm()*b.norm())) for a in pieces[:3]] for b in pieces[:3]])
    m._save_prefix=False
    m._taps=None
    m._resume=prefix
    equal('cache_check',run('cached'),original)
    del original,observed,pieces
    t.manual_seed(11012)
    pars={i:((t.randn(4,3072)/math.sqrt(3072)).requires_grad_(),
             (t.randn(2304,4)*.001).requires_grad_()) for i in w}
    m._resume=None
    a=run('perturbed',pars)
    m._resume=prefix
    b=run('cached_perturbed',pars)
    equal('perturbed_check',b,a)
    for _,gs in [a,b]:
        for i,(u,v) in pars.items():
            t.testing.assert_close(gs[str(i)+'A'],v.T@gs[i],atol=1.e-5,rtol=2.e-4)
            t.testing.assert_close(gs[str(i)+'B'],gs[i]@u.T,atol=1.e-5,rtol=2.e-4)
    emit('passed',fit_steps=0)
if __name__=='__main__':
    with t.enable_grad():check()
