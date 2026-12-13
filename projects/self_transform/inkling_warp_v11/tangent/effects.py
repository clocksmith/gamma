"""Numerical score interpolation and best hidden-response approximation at a single site."""
import torch as t

def jac(keys,grads,u):
    return ((grads.double()@u.double())[:,:,None]*keys.double()).sum(1)

def ratio(num,den):
    return float(num.norm()/den.norm()) if bool(den.norm()) else None

def vector(z):
    assert t.isfinite(z).all()
    return z.tolist()

def profile(h):
    left,s,right=t.linalg.svd(h,full_matrices=False)
    selected=s>s.max()*1e-12
    inverse=(right[selected].T/s[selected])@left[:,selected].T
    return dict(rank=int(selected.sum()),values=vector(s)),inverse

def l2(z):return float(z.norm())

def diagnostics(keys,grads,u,h,pinv,reply):
    # reply[i,t,:] is D @ key[i,t,:], with no rounding to a model compute view.
    resp=reply.flatten(0,1)
    s=t.linalg.svdvals(resp)
    assert s[0]>0
    target=(reply*grads.double()).sum((1,2))
    v=pinv@target
    achieved=h@v
    hidden=(keys.double()@v)[...,None]*u.double()
    direct=(hidden*grads.double()).sum((1,2))
    assert t.allclose(direct,achieved,atol=1e-8,rtol=1e-8)
    return v,dict(key_effect=l2(resp),values=vector(s),best_one=ratio(s[1:],s),
                  best_four=ratio(s[4:],s),matched_hidden_error=ratio(hidden-reply,reply),
                  linear=vector(target),achieved=vector(achieved),
                  relative_error=ratio(achieved-target,target),
                  norm_ratio=l2(v)/(keys.size(-1)**.5),
                  adapter_norm=l2(v)*l2(u.double()))

def nonlinear(base,actual,alt,linear):
    base,actual,alt=base.double(),actual.double(),alt.double()
    forecast=base+t.as_tensor(linear,dtype=t.float64)
    return dict(base=vector(base),actual=vector(actual),rank_one=vector(alt),
                disagreed=int(((actual>0)!=(alt>0)).sum()),
                changed=int(((actual>0)!=(base>0)).sum()),
                changed_adapter=int(((alt>0)!=(base>0)).sum()),
                max_abs=float((actual-alt).abs().max()),
                relative_error=ratio(actual-alt,actual-base),
                target_linearization=ratio(forecast-actual,actual-base),
                interpolant_linearization=ratio(forecast-alt,actual-base))
